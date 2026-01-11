"""
Helper script to add the Smokology logo.
Place 'logo.png' in this folder and run this script.
"""
from PIL import Image
import os

# Check if logo.png exists
if not os.path.exists('logo.png'):
    print("ERROR: Please place 'logo.png' in this folder first!")
    print(f"Current folder: {os.getcwd()}")
    exit(1)

# Convert to ICO for EXE icon
try:
    img = Image.open('logo.png')
    # Create multiple sizes for better quality
    img.save('logo.ico', format='ICO', sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)])
    print("✓ Created logo.ico for EXE icon")
except Exception as e:
    print(f"ERROR creating .ico: {e}")
    exit(1)

print("\nSetup complete!")
print("Now run: pyinstaller --noconsole --onefile --icon=logo.ico --add-data \"logo.png;.\" --name \"AC Infinity Controller\" --clean simple_gui_enhanced.py")
