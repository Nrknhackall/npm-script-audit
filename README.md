# npm-script-audit

Offline `package.json` scripts inspector. It checks the scripts object and empty commands, reports chained shell expressions for portability review, and verifies literal local `node file.js` targets remain inside the project and exist. It never runs scripts or installs packages.

## Requirements

Python 3.11 or newer. Standard library only.

## Usage

```powershell
python npm_script_audit.py path\to\package.json
python npm_script_audit.py path\to\package.json --json
```

Shell chaining and piping are review-level findings. Missing/escaping literal Node targets and malformed script structures are errors. Dynamic targets and other command forms are not resolved. Exit codes: 0 no errors, 1 errors, 2 unreadable/invalid JSON.

## Tests

```powershell
python -m unittest -v
```

## License

MIT. See [LICENSE](LICENSE).
