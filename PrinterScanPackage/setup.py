import shutil
import ipaddress
import os
import subprocess
import sys

def is_valid_subnet(subnet):
    try:
        ipaddress.ip_network(subnet + ".0/24", strict=False)
        return True
    except ValueError:
        return False

def rollback_from_backup():
    bkp_dir = os.path.dirname(os.path.abspath(__file__))
    bkp_path = os.path.join(bkp_dir, "backup.py")
    bkp = open(bkp_path, "r", encoding="utf-8").read()
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(bkp)
        f.close()

def edit_script(placeholder, value):
    global script_text
    script_text = script_text.replace(placeholder, value)

def install_dependencies():
    packages = ["pysnmp", "openpyxl"]  # your actual packages
    for package in packages:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])

def start():
    g = 0
    print("Welcome to setup\nThis program will find all printers connected to a network in a subnet and write the data into printers.xlsl\nPlease choose how subnet will be handeled\n[\n1. Enter subnet manually each start\n2. Enter subnet only now at setup(can be changed by running startup again later)\n]")
    while True:
        choice = int(input())
        if choice == 1 or choice == 2:
            g = choice
            break
        else:
            print("not a valid choice, please enter [1/2]\nt\nPlease choose how subnet will be handeled\n[\n1. Enter subnet manually each start\n2. Enter subnet only now at setup(can be changed by running startup again later)\n]")
    if g == 1:
        edit_script("#placeholderSubnetInputOption#", "")
    elif g == 2:
        edit_script("#placeholderSubnetHardcodeOption#", '')
        while True:
            try:
                subnet = input("Enter subnet: ")
            except:
                if is_valid_subnet(subnet):
                    edit_script("#placeholder#", subnet)
                    break
                else:
                    print("Invalid subnet, please enter again\n")
        edit_script("#placeholder#", subnet)
    else:
        print("Exception occured, please try running the setup again.\nPress enter to exit...")
        input()
        return
    
    edit_script("#notEdited#", "")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script_text)

    print("The program will now install dependencies\n")
    install_dependencies()
    print("Setup is done, you can now click run.bat to run the program")


script_dir = os.path.dirname(os.path.abspath(__file__))
script_path = os.path.join(script_dir, "main.py")
script = open(script_path, "r", encoding="utf-8")
script_text = script.read()
script.close()

#if the file already went through setup rewrite it as new
if "#notEdited#" in script_text:
    pass
else:
    rollback_from_backup()

if not shutil.which("python"):
    print("Python not found. Please install from https://python.org and run setup again.")
    input("Press enter to exit...")
else:
    start()