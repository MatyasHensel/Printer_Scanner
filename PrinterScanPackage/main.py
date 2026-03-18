import asyncio
from pysnmp.hlapi import *
from pysnmp.hlapi.v3arch.asyncio import *
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font
import ipaddress
import os

#array for saving printer stats for further use
printerStats = []

#notEdited#

#find all printer ips
async def findPrinters(subnet, community="public"):
    printers = []
    tasks = []

    async def checkPrinter(ip):
        try:
            errorIndication, errorStatus, errorIndex, varBinds = await get_cmd(
                SnmpEngine(),
                CommunityData(community),
                await UdpTransportTarget.create((ip, 161), timeout=2.5, retries=0),
                ContextData(),
                ObjectType(ObjectIdentity("1.3.6.1.2.1.43.5.1.1.16.1"))  # printer model OID
            )
            if not errorIndication and not errorStatus:
                printers.append(ip)
        except:
            pass

    for i in range(1, 255):
        ip = f"{subnet}.{i}"
        tasks.append(checkPrinter(ip))

    await asyncio.gather(*tasks)
    return printers

async def get_printer(ip, oid, community="public"):
    results = {}
    async for errorIndication, errorStatus, errorIndex, varBinds in walk_cmd(
        SnmpEngine(),
        CommunityData(community),
        await UdpTransportTarget.create((ip, 161)),  # 161 is standard SNMP port
        ContextData(),
        ObjectType(ObjectIdentity(oid)),
        lexicographicMode=False
    ):
        if errorIndication:
            print(f"Error: {errorIndication}")
            break
        for varBind in varBinds:
            results[varBind[0].prettyPrint()] = varBind[1].prettyPrint()
    return results

#returns only useful data from raw data
def cleanData(data):
    clean = []
    for k, v in data.items():
        line = f"'{k}': '{v}'"
        if any(x in k for x in [
            "mib-2.43.11.1.1.9",
            "mib-2.43.11.1.1.8",
            "mib-2.43.11.1.1.6",
            "mib-2.25.3.2.1.3.1"
        ]):
            clean.append(line)
    return clean

#creates and returns printer object from clean data
def structureData(data):
    printer = {}
    printer["name"] = "Null"
    printer["tonerBlack"] = {"value": "Null", "status": "404"}
    printer["tonerCyan"] = {"value": "Null", "status": "404"}
    printer["tonerMagenta"] = {"value": "Null", "status": "404"}
    printer["tonerYellow"] = {"value": "Null", "status": "404"}

    # finds name
    for line in data:
        if "mib-2.25.3.2.1.3.1" in line:
            printer["name"] = str(line).split("'")[-2]
            break

    # matches toner name, current and max together by index
    for line in data:
        if "mib-2.43.11.1.1.6" in line:
            name = str(line).split("'")[-2]

            # decode hex if needed
            if name.startswith("0x"):
                try:
                    name = bytes.fromhex(name[2:]).decode("utf-8").strip("\x00")
                except:
                    pass
            name = name.upper()

            baseOid = str(line).split("'")[1]
            currentOid = baseOid.replace('1.1.6', '1.1.9')
            maxOid = baseOid.replace('1.1.6', '1.1.8')

            current = "Null"
            maximum = "Null"

            for i in data:
                if currentOid in i:
                    current = str(i).split("'")[-2]
                if maxOid in i:
                    maximum = str(i).split("'")[-2]

            try:
                value = f"{int(current) / int(maximum) * 100:.1f}%"
            except:
                value = current

            entry = {"value": value, "status": "found"}

            last = name[-1]

            if "BLACK" in name or "ČERNÁ" in name or last == "K":
                printer["tonerBlack"] = entry
            elif "CYAN" in name or "AZUROVÁ" in name or last == "C":
                printer["tonerCyan"] = entry
            elif "MAGENTA" in name or "PURPUROVÁ" in name or last == "M":
                printer["tonerMagenta"] = entry
            elif "YELLOW" in name or "ŽLUTÁ" in name or last == "Y":
                printer["tonerYellow"] = entry
            else:
                pass #print(f"Unknown toner color: {name}") #for debuging purpouses

    return printer

def printPrinter(printer, ip):
    # colors
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    CYAN   = "\033[96m"
    MAGENTA= "\033[95m"
    YELLOW = "\033[93m"
    BLACK  = "\033[90m"
    WHITE  = "\033[97m"
    GREEN  = "\033[92m"
    RED    = "\033[91m"

    def tonerColor(value, colorCode):
        try:
            percent = float(value.replace("%", ""))
            color = GREEN if percent > 30 else RED
        except:
            color = WHITE
        return f"{colorCode}{value}{RESET}"

    print(f"\n{BOLD}{WHITE}{'='*40}{RESET}")
    print(f"{BOLD}{WHITE}  Printer: {GREEN}{printer['name']}{RESET}")
    print(f"{BOLD}{WHITE}  IP     : {GREEN}{ip}{RESET}")
    print(f"{BOLD}{WHITE}{'='*40}{RESET}")
    print(f"  {CYAN}Cyan    : {tonerColor(printer['tonerCyan']['value'],    CYAN)}")
    print(f"  {MAGENTA}Magenta : {tonerColor(printer['tonerMagenta']['value'], MAGENTA)}")
    print(f"  {YELLOW}Yellow  : {tonerColor(printer['tonerYellow']['value'],  YELLOW)}")
    print(f"  {BLACK}Black   : {tonerColor(printer['tonerBlack']['value'],   BLACK)}")
    print(f"{BOLD}{WHITE}{'='*40}{RESET}\n")


def warnAboutToner():
    for printer in printerStats:
        p = printer["Printer"]
        ip = printer["ip"]
        name = p["name"]
        
        colors = {
            "Black": p["tonerBlack"],
            "Cyan": p["tonerCyan"],
            "Magenta": p["tonerMagenta"],
            "Yellow": p["tonerYellow"]
        }

        COLORS = {
            "Black":   "\033[90m",
            "Cyan":    "\033[96m",
            "Magenta": "\033[95m",
            "Yellow":  "\033[93m",
        }
        RESET = "\033[0m"
        RED   = "\033[91m"
        
        for colorName, toner in colors.items():
            if toner["status"] != "404":
                try:
                    if float(toner["value"].replace("%", "")) < 15:
                        color = COLORS.get(colorName, "\033[97m")
                        print(f"{RED}WARNING:{color} {name} {ip} is low on {colorName}{RESET}: {toner['value']}{RESET}")
                except:
                    pass

def editXl():
    xl_dir = os.path.dirname(os.path.abspath(__file__))
    xl_path = os.path.join(xl_dir, "printers.xlsx")
    wb = load_workbook(xl_path)
    ws = wb.active
    ws = wb["List1"]

    for row in ws.iter_rows():
        for cell in row:
            cell.value = None
            cell.font = Font()

    for i, printer in enumerate(printerStats, start=1):
        tonerBlack   = printer["Printer"]["tonerBlack"]
        tonerCyan    = printer["Printer"]["tonerCyan"]
        tonerMagenta = printer["Printer"]["tonerMagenta"]
        tonerYellow  = printer["Printer"]["tonerYellow"]
        statusStr = f"B:{tonerBlack['value']}"
        if tonerCyan["status"] == "404":
            pass
        else:
            statusStr += f" | C:{tonerCyan['value']} | M:{tonerMagenta['value']} | Y:{tonerYellow['value']}"

        name = printer["Printer"]["name"]
        ip = printer["ip"]

        ws.cell(row=i, column=1, value=name)
        ws.cell(row=i, column=2, value=ip)
        ws.cell(row=i, column=3, value=statusStr)
            
    wb.save(xl_path) 

def is_valid_subnet(subnet):
    try:
        ipaddress.ip_network(subnet + ".0/24", strict=False)
        return True
    except ValueError:
        return False

async def start(ip):
    result = await get_printer(ip, "1.3.6.1.2.1")

    clean = cleanData(result)
    printer = structureData(clean)
    printerStats.append({"Printer": printer, "ip": ip})
    printPrinter(printer, ip)

async def main():
    #placeholderSubnetHardcodeOption#subnet = "#placeholder#"
    while True:
        #placeholderSubnetInputOption#subnet = input("Enter subnet: ")
        if is_valid_subnet(subnet):
            break
        else:
            print("Invalid subnet, please enter again\n")
    print("Please close the excel sheet")
    print(f"\033[1m\033[97m{'='*40}\033[0m")
    print(f"\033[1m\033[97m  Scanning network...\033[0m")
    print(f"\033[1m\033[97m{'='*40}\033[0m")

    printers = await findPrinters(subnet)

    print(f"\033[92m  Found {len(printers)} printer(s)\033[0m")
    print(f"\033[1m\033[97m{'='*40}\033[0m\n")

    for printer in printers:
        await start(printer)

    print(f"\n\033[1m\033[97m{'='*40}\033[0m")
    print(f"\033[92m  Done. Cheacking printers that require attention.\033[0m")
    print(f"\033[1m\033[97m{'='*40}\033[0m\n")

    warnAboutToner()

    print("\n\n==========================================================\n Editing excel sheet")
    editXl()
    print("\n\nDone, press enter to exit")

    input()
    
asyncio.run(main())