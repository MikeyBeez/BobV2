import tkinter as tk
from tkinter import scrolledtext, Entry, Label, Frame, Button
import pyperclip
import time
import threading
import subprocess
import sys

if sys.platform != "darwin":
    print("ERROR: This script is designed for macOS.")
    sys.exit(1)

class SafariHarness:
    def __init__(self, root):
        self.root = root
        root.title("Safari Read/Write Harness")
        root.geometry("700x800")

        control_frame = Frame(root, padx=10, pady=10)
        control_frame.pack(fill='x')

        refresh_button = Button(control_frame, text="Show Tabs", command=self.refresh_system_state)
        refresh_button.pack(side='left', padx=(0, 10))

        # --- THE NEW "GET RESPONSE" BUTTON ---
        get_response_button = Button(control_frame, text="Get Last Response", command=self.get_last_response)
        get_response_button.pack(side='left', padx=(0, 10))
        # ---

        target_label = Label(control_frame, text="Tab Keyword:")
        target_label.pack(side='left')
        self.target_keyword_entry = Entry(control_frame, font=("Arial", 12))
        self.target_keyword_entry.pack(side='left', expand=True, fill='x')
        self.target_keyword_entry.insert(0, "Google AI Studio")

        self.chat_display = scrolledtext.Text(root, state='disabled', wrap=tk.WORD, font=("Monaco", 11))
        self.chat_display.pack(padx=10, pady=5, expand=True, fill='both')

        prompt_frame = Frame(root)
        prompt_frame.pack(fill='x', padx=10, pady=(0, 10))
        prompt_label = Label(prompt_frame, text="Your Prompt:")
        prompt_label.pack(side='left')
        self.prompt_entry = Entry(prompt_frame, font=("Arial", 12))
        self.prompt_entry.pack(side='left', expand=True, fill='x', padx=(5, 0))
        self.prompt_entry.bind("<Return>", self.handle_send_prompt)
        
        self.refresh_system_state()
        self.prompt_entry.focus_set()

    def _add_to_chat(self, speaker, text):
        self.root.after(0, self._update_chat_gui, speaker, text)

    def _update_chat_gui(self, speaker, text):
        self.chat_display.config(state='normal')
        self.chat_display.insert(tk.END, f"--- {speaker} ---\n", ("bold", f"{speaker.lower()}_tag"))
        self.chat_display.insert(tk.END, f"{text}\n\n")
        self.chat_display.config(state='disabled')
        self.chat_display.see(tk.END)

    def handle_send_prompt(self, event):
        prompt = self.prompt_entry.get()
        if not prompt: return
        self._add_to_chat("You", prompt)
        self.prompt_entry.delete(0, tk.END)
        threading.Thread(target=self.send_prompt_to_safari, args=(prompt,), daemon=True).start()

    def get_last_response(self):
        """Starts a thread to copy text from Safari and display it."""
        self._add_to_chat("System", "Attempting to copy response from Safari...")
        threading.Thread(target=self._execute_copy_from_safari, daemon=True).start()

    def _execute_copy_from_safari(self):
        """Worker thread that runs the copy AppleScript and reads the clipboard."""
        try:
            target_keyword = self.target_keyword_entry.get()
            if not target_keyword:
                self._add_to_chat("System", "ERROR: The 'Target Tab Keyword' box is empty.")
                return

            safe_keyword = target_keyword.replace('"', '\\"')
            
            # This AppleScript finds the tab, selects all, and copies to clipboard.
            applescript_command = f'''
            tell application "Safari"
                -- Find and activate the target tab first
                set target_found to false
                repeat with w in windows
                    repeat with t in tabs of w
                        if name of t contains "{safe_keyword}" then
                            set index of w to 1
                            set current tab of w to t
                            set target_found to true
                            exit repeat
                        end if
                    end repeat
                    if target_found then exit repeat
                end repeat
                if not target_found then error "No Safari tab found containing the keyword."
                activate
            end tell
            
            delay 0.5
            
            -- Now, use System Events to perform "Select All" and "Copy"
            tell application "System Events"
                keystroke "a" using command down
                delay 0.2
                keystroke "c" using command down
            end tell
            '''
            subprocess.run(["osascript", "-e", applescript_command], check=True, capture_output=True)
            
            # The text is now on the clipboard. Read it with pyperclip.
            clipboard_content = pyperclip.paste()
            
            # NOTE: This will copy the ENTIRE page. We can add parsing later.
            self._add_to_chat("Gemini", clipboard_content)
            self.root.after(100, self.root.lift)

        except Exception as e:
            self._add_to_chat("System", f"An error occurred while getting response: {e}")

    # (The refresh_system_state and its worker can be removed for simplicity if you like,
    # but I will leave them in as they are useful diagnostics)
    def refresh_system_state(self):
        self._add_to_chat("System", "Getting Safari state...")
        threading.Thread(target=self._execute_state_report_script, daemon=True).start()

    def _execute_state_report_script(self):
        # This function remains unchanged.
        try:
            applescript = '''
            set output to ""
            tell application "Safari"
                try
                    set front_window to front window
                    set front_tab to current tab of front_window
                    set output to output & "--- ACTIVE ELEMENT ---\\n" & "Window Title: " & (name of front_window) & "\\n" & "Active Tab: " & (name of front_tab) & "\\n\\n"
                on error
                    set output to output & "--- ACTIVE ELEMENT ---\\nNo active Safari window found.\\n\\n"
                end try
                set output to output & "--- AVAILABLE WINDOWS & TABS ---\\n"
                repeat with w in windows
                    set output to output & "Window: " & (name of w) & "\\n"
                    repeat with t in tabs of w
                        set output to output & "  - Tab: " & (name of t) & "\\n"
                    end repeat
                end repeat
            end tell
            return output
            '''
            result = subprocess.run(["osascript", "-e", applescript], check=True, capture_output=True, text=True)
            self._add_to_chat("System Report", result.stdout.strip())
        except Exception as e:
            self._add_to_chat("System", f"Failed to get Safari state: {e}")


    def send_prompt_to_safari(self, prompt):
        try:
            target_keyword = self.target_keyword_entry.get()
            if not target_keyword:
                self._add_to_chat("System", "ERROR: The 'Target Tab Keyword' box is empty.")
                return

            safe_keyword = target_keyword.replace('"', '\\"')
            safe_prompt = prompt.replace('\\', '\\\\').replace('"', '\\"')
            
            # This AppleScript is now simplified, as per your feedback.
            # It just activates the tab and types. You provide the click.
            applescript_command = f'''
            tell application "Safari"
                set target_found to false
                repeat with w in windows
                    repeat with t in tabs of w
                        if name of t contains "{safe_keyword}" then
                            set index of w to 1
                            set current tab of w to t
                            set target_found to true
                            exit repeat
                        end if
                    end repeat
                    if target_found then exit repeat
                end repeat
                if not target_found then error "No Safari tab found containing the keyword."
                activate
            end tell
            
            delay 0.5
            
            tell application "System Events"
                keystroke "{safe_prompt}"
                delay 0.2
                keystroke return using command down
            end tell
            '''
            subprocess.run(["osascript", "-e", applescript_command], check=True, capture_output=True)
            
            self.root.after(100, self.root.lift)

        except Exception as e:
            self._add_to_chat("System", f"An error occurred while sending prompt: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = SafariHarness(root)
    app.chat_display.tag_configure("bold", font=("Arial", 12, "bold"))
    app.chat_display.tag_configure("you_tag", foreground="blue")
    app.chat_display.tag_configure("gemini_tag", foreground="#33aa33")
    app.chat_display.tag_configure("system_tag", foreground="red")
    app.chat_display.tag_configure("system report_tag", foreground="#2a9d8f")
    root.mainloop()
