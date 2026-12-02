# Local StickLoom entry page

This source stages three visitor paths with actual local media, the private RC5 Windows candidate and editable guides. The assembled review package includes `media`, `downloads` and `source`.

From the extracted review bundle, run with Python 3.12:

```text
python serve.py --port 8798
```

Open http://127.0.0.1:8798/. This loopback server supports media seeking. Use the optional `--port` argument for an occupied port. The copy button uses the browser clipboard on loopback and offers keyboard selection if clipboard access is unavailable.
