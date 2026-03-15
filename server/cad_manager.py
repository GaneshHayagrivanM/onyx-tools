import win32com.client
import pythoncom

class CadManager:
    def __init__(self):
        self.acad = None
        self.doc = None
    
    def connect(self):
        try:
            # Initialize COM for the current thread (needed for Flask)
            pythoncom.CoInitialize()
            
            # Attempt to connect to a running instance of AutoCAD
            self.acad = win32com.client.GetActiveObject("AutoCAD.Application")
            self.doc = self.acad.ActiveDocument
            return True, "Connected"
        except Exception as e:
            print(f"Failed to connect to AutoCAD: {e}")
            self.acad = None
            self.doc = None
            return False, str(e)


    def send_command(self, command_str):
        """
        Sends a command string to the AutoCAD command line.
        Ensures a connection exists before sending.
        """
    def send_command(self, command_str):
        pythoncom.CoInitialize()
        
        # Ensure initial connection
        if not self.acad or not self.doc:
            connected, err = self.connect()
            if not connected:
                return f"Error: Could not connect to AutoCAD. {err}"
        
        # Helper to prepare command string
        cmd = command_str
        if not cmd.endswith("\n") and not cmd.endswith(" "):
            cmd += "\n"

        try:
            self.doc.SendCommand(cmd)
            return "Success"
        except Exception as first_err:
            print(f"SendCommand failed: {first_err}. Attempting reconnection...")
            # Retry once
            connected, err = self.connect()
            if not connected:
                return f"Error: Reconnection failed. {err}"
            
            try:
                self.doc.SendCommand(cmd)
                return "Success"
            except Exception as second_err:
                return f"Error sending command after reconnection: {second_err}"

    def load_lisp(self, lisp_path):
        """
        Loads a LISP file into the current document.
        """
        # Escape backslashes for LISP string
        lisp_path = lisp_path.replace("\\", "/")
        cmd = f'(load "{lisp_path}")'
        return self.send_command(cmd)
