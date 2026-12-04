import serial
import serial.tools.list_ports
import time
import re
from datetime import datetime

# --- CONFIGURAZIONE ---
BAUD_RATE = 9600
PORTA = None      # Es. 'COM3' su Windows o '/dev/ttyACM0' su Linux/Mac (None = auto)
N_SECTORS = 8    # Imposta lo stesso identico numero di N_SECTORS del tuo config.h

def ora_attuale():
    return datetime.now().strftime("%H:%M:%S")

def trova_porta_arduino():
    porte = serial.tools.list_ports.comports()
    for p in porte:
        if "Arduino" in p.description or "CH340" in p.description or "USB" in p.description:
            return p.device
    return porte[0].device if porte else None

def stampa_stato_radar(stato_sistema, settori):
    print("\n" + "=" * 65)
    print(f" [{ora_attuale()}] STATO SISTEMA: {stato_sistema}")
    print("-" * 65)
    if stato_sistema == "IDLE":
        print(" Sistema in IDLE (MCU in deep sleep).")
    else:
        for s in range(N_SECTORS):
            # Mostra i settori da 1 a N come richiesto dalla traccia
            print(f" Settore {s + 1:2d}: {settori[s]}")
    print("=" * 65)

def main():
    porta_da_usare = PORTA if PORTA else trova_porta_arduino()
    if not porta_da_usare:
        print("Nessun dispositivo seriale trovato. Controlla il cavo!")
        return

    stato_sistema = "UNKNOWN"
    settori = ["Non ancora scansionato"] * N_SECTORS
    ultimo_settore_letto = None
    ultimo_timestamp_rilevamento = None

    print(f"Connessione a {porta_da_usare} a {BAUD_RATE} baud...")

    try:
        with serial.Serial(porta_da_usare, BAUD_RATE, timeout=0.5) as ser:
            time.sleep(2)  # Attende il riavvio di Arduino all'apertura della seriale
            print("Connesso! In attesa di dati da Arduino (premi START)...\n")

            while True:
                if ser.in_waiting > 0:
                    riga = ser.readline().decode('utf-8', errors='ignore').strip()
                    if not riga:
                        continue

                    # 1. Cambio di stato (es. "STATE:WORKING", "STATE:ALARM", "STATE:IDLE")
                    if riga.startswith("STATE:"):
                        stato_sistema = riga.split(":", 1)[1].strip()
                        if stato_sistema == "IDLE":
                            settori = ["Non ancora scansionato"] * N_SECTORS
                        stampa_stato_radar(stato_sistema, settori)

                    # 2. Riga settore (es. "SCANNING THIS SECTOR: 3 Found" o "3 Not Found")
                    elif riga.startswith("SCANNING THIS SECTOR:"):
                        match = re.search(r"SCANNING THIS SECTOR:\s*(\d+)\s*(Found|Not Found)", riga)
                        if match:
                            settore = int(match.group(1))
                            trovato = (match.group(2) == "Found")
                            ultimo_settore_letto = settore

                            if 0 <= settore < N_SECTORS:
                                if trovato:
                                    ultimo_timestamp_rilevamento = ora_attuale()
                                    settori[settore] = f"OGGETTO RILEVATO alle {ultimo_timestamp_rilevamento} (lettura distanza...)"
                                else:
                                    ultimo_timestamp_rilevamento = None
                                    settori[settore] = "Libero (Not Found)"
                                    stampa_stato_radar(stato_sistema, settori)

                    # 3. Riga distanza (funziona sia con "At 14.5 distance" che "At 14.5distance")
                    elif riga.startswith("At ") and ultimo_settore_letto is not None:
                        match_dist = re.search(r"At\s+([-\d.]+)\s*distance", riga)
                        if match_dist and 0 <= ultimo_settore_letto < N_SECTORS:
                            distanza = float(match_dist.group(1))
                            if not settori[ultimo_settore_letto].startswith("Libero"):
                                ts = ultimo_timestamp_rilevamento or ora_attuale()
                                settori[ultimo_settore_letto] = f"OGGETTO RILEVATO a {distanza:.1f} cm (alle {ts})"
                                stampa_stato_radar(stato_sistema, settori)

    except serial.SerialException as e:
        print(f"Errore seriale: {e}")
    except KeyboardInterrupt:
        print("\nChiusura Console Subsystem.")

if __name__ == "__main__":
    main()