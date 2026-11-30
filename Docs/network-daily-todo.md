# LedgerSense: Daily Network To-Do

Connects the Mac (development) to TallyPrime on the office PC.

**Fixed addresses (current, until router reservations are set):**

| Device | Address | Notes |
|---|---|---|
| Tally PC | `192.168.1.11` | Changes if not reserved |
| Mac | changes daily | Read with `ipconfig getifaddr en0` |
| Tally port | `9000` | Only the Mac rule may reach it |
| App ports | `3000`, `8000` | Office subnet `192.168.1.0/24` |

---

## Definitions

- **Network profile:** The category Windows gives a network: Public, Private, or Domain. Firewall rules apply per profile.
- **Allow rule / Block rule:** Allow permits traffic, Block refuses it. **A Block rule always overrides an Allow rule.**
- **RemoteAddress:** The IP a rule accepts connections from.
- **DHCP:** The router hands out IP addresses. Without a reservation, addresses can change.
- **DHCP reservation:** A router setting that ties a device's MAC address to a fixed IP.
- **MAC address:** A device's hardware ID. It does not change, so reservations use it.
- **LISTENING (netstat):** `0.0.0.0:9000 LISTENING` means Tally accepts network connections. `127.0.0.1` only would mean local only.
- **Drop:** Windows silently discards the packet. A `nc` timeout means a drop. A refusal means nothing is listening.

---

## When leaving the office

- [ ] **PC (PowerShell as admin):** disable the Mac rule so no old address stays open.
  ```powershell
  Disable-NetFirewallRule -DisplayName "LedgerSense dev Mac to Tally 9000"
  ```
- [ ] Leave TallyPrime running if the office uses it.

## At home (Mac only)

- [ ] Use recorded captures and the mock Tally server for development. The office PC can't be reached from home, and that is expected.

## When arriving at the office

- [ ] **Mac:** connect to the office Wi-Fi, not a hotspot or guest network.
  ```bash
  source /Users/vijay/LedgerSense/.venv/bin/activate
  ipconfig getifaddr en0
  ```
  Note the address as `MAC_IP`.

- [ ] **PC:** confirm the PC address is still `192.168.1.11`.
  ```powershell
  ipconfig | findstr IPv4
  ```
  If it differs, use the new address in the test step below.

- [ ] **PC:** confirm the network is Private.
  ```powershell
  Get-NetConnectionProfile | Format-Table Name, NetworkCategory -AutoSize
  ```

- [ ] **PC:** open TallyPrime with `SAI AUTO SPARES (2026-27)` loaded, then confirm it listens.
  ```powershell
  netstat -ano | findstr :9000
  ```
  You need a `0.0.0.0:9000 LISTENING` line.

- [ ] **PC:** enable the rule and set it to the Mac's address.
  ```powershell
  Enable-NetFirewallRule -DisplayName "LedgerSense dev Mac to Tally 9000"
  Set-NetFirewallRule -DisplayName "LedgerSense dev Mac to Tally 9000" -RemoteAddress MAC_IP
  ```

- [ ] **PC:** confirm the rule's address.
  ```powershell
  Get-NetFirewallRule -DisplayName "LedgerSense dev Mac to Tally 9000" | Get-NetFirewallAddressFilter | Format-List RemoteAddress
  ```

- [ ] **Mac:** test the connection.
  ```bash
  nc -vz -G 5 192.168.1.11 9000
  ```
  `succeeded` means you're connected.

- [ ] **Mac:** start the backend, pointing its Tally address at `192.168.1.11:9000`.

## If a Windows prompt appears for TallyPrime

- [ ] Click **Allow access** with only **Private** ticked, or close the window with the **X** button.
- [ ] **Never click Cancel.** It saves a Block rule, which silently drops the Mac's connection.

## If the test times out

- [ ] **PC:** note the time, retry from the Mac, then check for new drops.
  ```powershell
  Get-Date -Format "yyyy-MM-dd HH:mm:ss"
  Get-Content "C:\Windows\System32\LogFiles\Firewall\pfirewall.log" -Tail 30 | Select-String " 9000 "
  ```
  Only lines after the timestamp count. New `DROP` lines from the Mac mean a Block rule is interfering.

- [ ] **PC:** look for enabled inbound Block rules.
  ```powershell
  Get-NetFirewallRule -Enabled True -Direction Inbound -Action Block | Format-Table DisplayName, Profile -AutoSize
  ```
  Remove any `TallyPrime` Block rule:
  ```powershell
  Get-NetFirewallRule -DisplayName "TallyPrime" | Where-Object Action -eq "Block" | Remove-NetFirewallRule
  ```

- [ ] **PC:** if `netstat` shows nothing, TallyPrime is not running or has no company open. Open it and retry.

---

## One-time setup (do once, to stop the daily address changes)

- [ ] **Router:** reserve `192.168.1.11` for the PC's MAC address `18:c0:4d:d7:cf:cd`.
- [ ] **Mac:** turn off Private Wi-Fi Address for the office network (System Settings → Wi-Fi → Details).
- [ ] **Mac:** find the Wi-Fi MAC with `ifconfig en0 | grep ether`, then reserve a fixed address for it in the router.
- [ ] Reconnect both devices so they take the reserved addresses.
- [ ] After reservations, update the rule's `RemoteAddress` only if the Mac's reserved address changes.

## Do not do

- Do not use the whole subnet (`192.168.1.0/24`) for the Tally rule. Tally has no authentication.
- Do not allow TallyPrime on Public networks.
- Do not delete `pfirewall.log` while logging is on. Read the newest lines instead.
- Do not click Cancel on Windows firewall prompts for TallyPrime.
