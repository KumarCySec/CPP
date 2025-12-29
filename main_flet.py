import flet as ft
from cpp_spc.database.db_manager import DatabaseManager
# from cpp_spc.core.serial_manager import SerialManager # QT Dependent
from cpp_spc.ui_flet.utils.serial_manager_flet import SerialManagerFlet
from cpp_spc.ui_flet.app_layout import AppLayout

def main(page: ft.Page):
    # Window Setup
    page.title = "Industrial SPC System - Cherry Precision"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.window.width = 1200
    page.window.height = 800
    
    # Managers (Backend Reuse)
    db_manager = DatabaseManager()
    serial_manager = SerialManagerFlet(simulate=True) # Default to Sim to avoid crashes

    
    # Main Layout
    app = AppLayout(page, db_manager, serial_manager)
    
    page.add(app)
    
    # Cleanup on exit
    def on_disconnect(e):
        print("Closing Serial Connection...")
        serial_manager.stop()
        
    page.on_disconnect = on_disconnect

if __name__ == "__main__":
    ft.run(main)
