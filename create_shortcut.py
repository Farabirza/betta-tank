"""Puts a "Betta Tank" shortcut with its own icon on the desktop.  Run:  python create_shortcut.py"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

SCRIPT = r"""
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Betta Tank.lnk'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = $env:BT_PYTHONW
$s.Arguments = '"' + (Join-Path $env:BT_DIR 'betta_tank.py') + '"'
$s.WorkingDirectory = $env:BT_DIR
$s.IconLocation = (Join-Path $env:BT_DIR 'betta.ico') + ',0'
$s.Description = 'A betta that lives on your desktop'
$s.Save()
Write-Output $link
"""


def main():
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")     # no console window
    env = dict(os.environ, BT_PYTHONW=pythonw, BT_DIR=HERE)
    subprocess.run(["powershell", "-NoProfile", "-Command", SCRIPT], env=env, check=True)


if __name__ == "__main__":
    main()
