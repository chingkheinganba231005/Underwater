# PSP game: browser play and reverse engineering

Two separate goals, with very different amounts of work:

| Goal | How | Effort |
|---|---|---|
| Play the game in a browser | `../psp-web/`: PPSSPP compiled to WebAssembly | Works now |
| Decompile the game | The steps below | Starting point in a day; a full rebuildable decompilation is months to years |

## 1. Play it in a browser (`psp-web/`)

The GTA V-style browser projects stream the original game files into a native engine
rebuilt for the web. For a PSP game, the equivalent that works today is running the
emulator itself in the browser. `psp-web/index.html` loads the PPSSPP emulator (WebAssembly,
through EmulatorJS) and plays an ISO the player picks from their own disk.

```sh
cd psp-web
python3 -m http.server 8000      # then open http://localhost:8000
```

* The emulator needs threads, so the page must be cross-origin isolated.
  `coi-serviceworker.min.js` handles that, even on GitHub Pages (the page reloads once).
* Use desktop Chrome or Edge. Expect lower speed than desktop PPSSPP.
* The ISO is never uploaded. Don't host the ISO itself publicly: it is copyrighted.

## 2. Unpack the ISO

```sh
python3 extract_iso.py GAME.iso
```

This extracts the files, prints the game title and ID, and says whether the main
executable `PSP_GAME/SYSDIR/EBOOT.BIN` is encrypted. It also writes `report.json`.

## 3. Decrypt the executable

Retail EBOOT.BIN files are almost always encrypted (`~PSP` header). Either of these works:

* **PPSSPP (desktop):** Settings → Tools → Developer tools → enable
  *Dump decrypted EBOOT.BIN on game boot*, start the game, then take the file from
  `memstick/PSP/SYSTEM/DUMP/`.
* **pspdecrypt** (github.com/John-K/pspdecrypt): `pspdecrypt EBOOT.BIN`.

Do the same for any encrypted `.prx` modules the game ships.

## 4. Decompile

1. Install Ghidra plus the Allegrex (PSP CPU) extension: github.com/kotcrab/ghidra-allegrex.
2. Import the decrypted ELF/PRX. The extension recognises PSP modules, so imports and
   exports (`sceKernel*`, `sceGu*` …) come out named, which gives you a head start.
3. Use PPSSPP's debugger (Debug → Disassembly, or the web debugger at
   `http://localhost:<port>` with the remote debugger enabled) to match code to what
   happens on screen, then rename functions in Ghidra.
4. Game data (models, textures, scripts) is usually in a custom archive under `USRDIR/`.
   Identifying those formats is per-game work. Search for the game ID in the PSP modding
   community first; many games already have documented formats and tools.

A *matching* decompilation (C code that recompiles to the identical binary, which is what
made the Mario 64 and GTA ports possible) needs the original compiler (PSP SN Systems /
GCC versions) and is a long-term community-scale project. Once the game is identified,
check whether one already exists before starting.
