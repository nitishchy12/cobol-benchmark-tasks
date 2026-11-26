# Vendored codebase: legacy COBOL account management system

| Field   | Value |
|---------|-------|
| Source  | https://github.com/skills/modernize-your-legacy-code-with-github-copilot |
| Path    | `src/cobol/` (`main.cob`, `operations.cob`, `data.cob`) |
| Commit  | `5172a5c58cfa7e25480981ca0b72c4714ff99754` (2026-04-15) |
| Licence | MIT, Copyright (c) GitHub, Inc. (see `LICENSE`, copied unchanged) |
| Size    | 99 lines of COBOL in 3 programs |

The three `.cob` files are byte-for-byte copies of the upstream files at the
commit above. Only the COBOL sources and the licence were vendored; the
upstream exercise text, workflows and images are not needed.

## Build and run (Ubuntu 24.04, `apt install gnucobol3`)

```bash
cobc -x src/cobol/main.cob src/cobol/operations.cob src/cobol/data.cob -o accountsystem
printf '1\n4\n' | ./accountsystem
```

## SHA-256 of the vendored files

```
cd35957e7f357938a6b43835cdc054e40f522474142dbe0c9cd066bdb3c75e56  LICENSE
2b1a0396eaa2122028f85989d9fbcfbbb318619a8c991074f556afa2072f3a21  src/cobol/data.cob
fdc9bb210b1a18809cbb8ae1cded1997661a081a3fd01ba989b98cfb27177f98  src/cobol/main.cob
bf1588199cf852fd99794800df6434624654b458b0f6df7d55110306a650217f  src/cobol/operations.cob
```
