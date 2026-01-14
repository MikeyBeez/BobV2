#!/usr/bin/env python3

import subprocess
import time
import re

class GeminiSafariREPL:
    def __init__(self):
        self.selected_tab = None
        self.selected_window = None
        self.last_response_length = 0
    
    def list_safari_tabs(self):
        """List all Safari tabs and let user select one"""
        script = '''
        tell application "Safari"
            set output to ""
            repeat with w from 1 to count of windows
                repeat with t from 1 to count of tabs in window w
                    set tabName to name of tab t of window w
                    set tabURL to URL of tab t of window w
                    set output to output & w & "," & t & "," & tabName & "|" & tabURL & "\n"
                end repeat
            end repeat
            return output
        end tell
        '''
        
        try:
            result = subprocess.run(['osascript', '-e', script], 
                                  capture_output=True, text=True, check=True, timeout=10)
            
            tabs_info = []
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    parts = line.split(',', 2)
                    if len(parts) >= 3:
                        window = int(parts[0])
                        tab = int(parts[1])
                        rest = parts[2].split('|')
                        name = rest[0] if rest else "Unknown"
                        url = rest[1] if len(rest) > 1 else "Unknown"
                        tabs_info.append((window, tab, name, url))
            
            return tabs_info
            
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            print(f"Error listing Safari tabs: {e}")
            return []
    
    def select_tab(self):
        """Show tabs and let user select"""
        print("Finding Safari tabs...")
        tabs = self.list_safari_tabs()
        
        if not tabs:
            print("No Safari tabs found. Is Safari running?")
            return False
        
        print(f"\nFound {len(tabs)} Safari tabs:")
        gemini_tabs = []
        
        for i, (window, tab, name, url) in enumerate(tabs):
            is_gemini = "gemini.google.com" in url
            marker = " [GEMINI]" if is_gemini else ""
            print(f"  {i}: {name[:50]}...{marker}")
            print(f"      {url[:80]}...")
            if is_gemini:
                gemini_tabs.append(i)
        
        # Select tab
        if gemini_tabs:
            if len(gemini_tabs) == 1:
                choice = gemini_tabs[0]
                print(f"\nAuto-selecting Gemini tab {choice}")
            else:
                choice = int(input(f"\nChoose Gemini tab ({', '.join(map(str, gemini_tabs))}): "))
        else:
            choice = int(input(f"\nChoose tab (0-{len(tabs)-1}): "))
        
        self.selected_window, self.selected_tab, _, _ = tabs[choice]
        print(f"Selected: Window {self.selected_window}, Tab {self.selected_tab}")
        return True
    
    def execute_js_in_safari(self, js_code):
        """Execute JavaScript in the selected Safari tab"""
        # Escape the JavaScript properly for AppleScript
        js_escaped = js_code.replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ')
        
        script = f'''
        tell application "Safari"
            tell tab {self.selected_tab} of window {self.selected_window}
                do JavaScript "{js_escaped}"
            end tell
        end tell
        '''
        
        try:
            result = subprocess.run(['osascript', '-e', script], 
                                  capture_output=True, text=True, check=True, timeout=30)
            return True, result.stdout.strip()
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            return False, f"Error: {e}"
    
    def send_prompt(self, prompt):
        """Send prompt to Gemini"""
        # Escape prompt for JavaScript
        escaped = prompt.replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n')
        
        js_code = f'''
        (function() {{
            const inputs = document.querySelectorAll('div[contenteditable="true"]');
            let targetInput = null;
            
            for (let input of inputs) {{
                const ariaLabel = input.getAttribute('aria-label');
                if (ariaLabel && ariaLabel.toLowerCase().includes('prompt')) {{
                    targetInput = input;
                    break;
                }}
            }}
            
            if (!targetInput && inputs.length > 0) {{
                targetInput = inputs[0];
            }}
            
            if (targetInput) {{
                targetInput.focus();
                targetInput.textContent = '{escaped}';
                targetInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                
                setTimeout(() => {{
                    const event = new KeyboardEvent('keydown', {{
                        key: 'Enter',
                        keyCode: 13,
                        which: 13,
                        bubbles: true
                    }});
                    targetInput.dispatchEvent(event);
                }}, 100);
                
                return 'SUCCESS';
            }} else {{
                return 'ERROR: No input found';
            }}
        }})();
        '''
        
        success, result = self.execute_js_in_safari(js_code)
        return success and 'SUCCESS' in result, result
    
    def get_response(self):
        """Get the latest response from Gemini"""
        js_code = '''
        (function() {
            let responseText = '';
            
            // Try markdown container
            const markdown = document.querySelector('div.markdown.markdown-main-panel');
            if (markdown) {
                responseText = markdown.innerText || markdown.textContent;
            }
            
            // Fallback: response content
            if (!responseText) {
                const containers = document.querySelectorAll('div.response-content');
                if (containers.length > 0) {
                    responseText = containers[containers.length - 1].innerText;
                }
            }
            
            // Last resort: substantial paragraphs
            if (!responseText) {
                const paras = Array.from(document.querySelectorAll('p'))
                    .filter(p => p.innerText.length > 20);
                if (paras.length > 0) {
                    responseText = paras[paras.length - 1].innerText;
                }
            }
            
            return responseText || 'NO_RESPONSE';
        })();
        '''
        
        success, result = self.execute_js_in_safari(js_code)
        if success and result and result != 'NO_RESPONSE':
            return result
        return None
    
    def wait_for_response(self, timeout=60):
        """Wait for response to complete"""
        print("Waiting for response", end="", flush=True)
        start_time = time.time()
        last_content = ""
        stable_count = 0
        
        time.sleep(2)  # Initial wait for response to start
        
        while (time.time() - start_time) < timeout:
            response = self.get_response()
            
            if response and response != last_content:
                last_content = response
                stable_count = 0
                print(".", end="", flush=True)
            elif response and response == last_content and len(response) > 10:
                stable_count += 1
                if stable_count >= 3:
                    print(" Done!")
                    return response
            
            time.sleep(1.5)
        
        print(" Timeout!")
        return last_content if last_content else "No response captured"
    
    def run_repl(self):
        """Run the interactive REPL"""
        print("=== Gemini Safari REPL ===")
        print("Connect to your existing Safari Gemini tab")
        print("Safari stays fully usable - you can login, navigate, etc.\n")
        
        if not self.select_tab():
            return
        
        print("\nConnected! Type your prompts (or 'quit' to exit):\n")
        
        while True:
            try:
                prompt = input("You: ").strip()
                
                if prompt.lower() in ['quit', 'exit', 'q']:
                    break
                
                if not prompt:
                    continue
                
                print("Sending...")
                success, msg = self.send_prompt(prompt)
                
                if not success:
                    print(f"Error sending: {msg}")
                    continue
                
                response = self.wait_for_response()
                
                print(f"\nGemini: {response}\n")
                print("-" * 60)
                
            except KeyboardInterrupt:
                print("\n\nGoodbye!")
                break
            except Exception as e:
                print(f"\nError: {e}")
                print("Continuing...\n")

if __name__ == "__main__":
    repl = GeminiSafariREPL()
    repl.run_repl()
