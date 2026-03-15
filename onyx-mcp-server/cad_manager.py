import win32com.client
import pythoncom

class CadManager:
    def __init__(self):
        self.acad = None
        self.doc = None

    def log(self, message):
        """Logs a message to stderr to avoid corrupting stdout (used by MCP)"""
        import sys
        sys.stderr.write(f"{message}\n")
        sys.stderr.flush()
    
    def connect(self):
        try:
            # Initialize COM for the current thread (needed for Flask)
            pythoncom.CoInitialize()
            
            # Attempt to connect to a running instance of AutoCAD
            self.acad = win32com.client.GetActiveObject("AutoCAD.Application")
            self.doc = self.acad.ActiveDocument
            return True, "Connected"
        except Exception as e:
            self.log(f"Failed to connect to AutoCAD: {e}")
            self.acad = None
            self.doc = None
            return False, str(e)


    def send_command(self, command_str):
        """
        Sends a command string to the AutoCAD command line.
        Ensures a connection exists before sending.
        """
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
            self.log(f"SendCommand failed: {first_err}. Attempting reconnection...")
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

    def save_current_drawing(self, filepath: str) -> bool:
        """
        Save current AutoCAD drawing as a PNG image using PlotToFile.
        Returns True if successful, False otherwise.
        """
        try:
            pythoncom.CoInitialize()
            
            # Ensure connection
            if not self.acad or not self.doc:
                connected, _ = self.connect()
                if not connected:
                    self.log("Failed to connect to AutoCAD for plotting")
                    return False

            # 1. Prepare Filepath
            import os
            filepath = os.path.abspath(filepath)
            if not filepath.lower().endswith(".png"):
                filepath += ".png"
            
            # Delete existing file
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except OSError:
                    self.log(f"Warning: Could not remove existing file {filepath}")
                    pass 

            # 2. Zoom Extents
            try:
                self.acad.ZoomExtents()
            except Exception:
                try:
                    self.doc.SendCommand("_ZOOM _E\n")
                except Exception:
                    pass

            # 3. Disable Background Plotting
            try:
                self.doc.SetVariable("BACKGROUNDPLOT", 0)
            except Exception as e:
                self.log(f"Warning: Could not set BACKGROUNDPLOT: {e}")

            # 4. Configure Layout
            layout = self.doc.ActiveLayout
            try:
                layout.RefreshPlotDeviceInfo()
            except Exception:
                pass

            # Set plotter to "PublishToWeb PNG.pc3" or similar
            png_plotter = "PublishToWeb PNG.pc3"
            try:
                layout.ConfigName = png_plotter
            except Exception:
                # Fallback search
                try:
                    plot_configs = layout.GetPlotDeviceNames()
                    png_plotter = next((x for x in plot_configs if "png" in x.lower()), "PublishToWeb PNG.pc3")
                    layout.ConfigName = png_plotter
                except Exception as e:
                    self.log(f"Error configuring plotter: {e}")
                    return False

            try:
                layout.RefreshPlotDeviceInfo()
            except Exception:
                pass

            # 5. Set Resolution (Paper Size)
            # Try high res, fall back to whatever is available
            desired_media = "Sun_Hi-Res_(1600.00_x_1280.00_Pixels)"
            try:
                media_names = layout.GetCanonicalMediaNames()
                if desired_media in media_names:
                    layout.CanonicalMediaName = desired_media
                else:
                    # Pick largest? or just last
                    if media_names:
                        layout.CanonicalMediaName = media_names[-1]
            except Exception as e:
                self.log(f"Warning setting media name: {e}")

            # 6. Set Scale and Area
            # acDisplay = 0, acExtents = 1, acLimits = 2, acView = 3, acWindow = 4, acLayout = 5
            try:
                layout.PlotType = 1 # acExtents
                layout.UseStandardScale = True
                layout.StandardScale = 0   # acScaleToFit
                layout.CenterPlot = True
            except Exception as e:
                 self.log(f"Warning setting plot settings: {e}")

            try:
                layout.RefreshPlotDeviceInfo()
            except Exception:
                pass

            # 7. Execute Plot
            self.log(f"Plotting to file: {filepath}")
            
            # PlotToFile(PlotFile, PlotConfig)
            # Some versions might take order differently or just one arg if config set on layout
            # But the method signature usually: PlotToFile(PlotFile, [PlotConfig])
            result = self.doc.Plot.PlotToFile(filepath, png_plotter)

            if result:
                return True
            else:
                self.log("AutoCAD reported plot failure")
                return False
            
        except Exception as e:
            self.log(f"Failed to save PNG: {str(e)}")
            return False

