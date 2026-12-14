"""Keep Code 1.88.1's bundled JavaScript debugger sockets inside sun_path."""
from pathlib import Path

# The upstream extension creates multiple listeners per session. On BB10,
# the app's long private tmpdir leaves only 19 bytes for each socket name.
# Put the randomness first so that concurrent listeners never share a PID prefix.
ORIGINAL = 'dH=()=>Oe.join(t6,`node-cdp.${process.pid}-${(0,eT.randomBytes)(4).toString("hex")}-${r6++}.sock`)'
PATCHED = '''dH=()=>{if(process.platform!=="qnx")return (''' + ORIGINAL[3:] + ''')();const socket=Oe.join(t6,"d-"+(0,eT.randomBytes)(9).toString("base64url"));if(Buffer.byteLength(socket)>103)throw new Error("BB10 debugger socket path exceeds 103 bytes");return socket}'''


def adapt_js_debug(app: Path):
    extension = app / 'extensions/ms-vscode.js-debug/src/extension.js'
    original = extension.read_bytes()
    if original.count(ORIGINAL.encode()) != 1:
        raise ValueError('Unexpected Code 1.88.1 JavaScript debugger socket factory')
    extension.write_bytes(original.replace(ORIGINAL.encode(), PATCHED.encode()))
    adapt_debug_helpers(app)


def adapt_debug_helpers(app: Path):
    # The watchdog and deferred attach helper start Electron as Node with a
    # minimal environment. Preserve the BB10 loader and asset search paths
    # without inheriting NODE_OPTIONS, which would recurse into the debugger.
    path = app / 'extensions/ms-vscode.js-debug/src/bootloader.js'
    original = path.read_bytes()
    marker = b'env:{NODE_INSPECTOR_INFO:'
    deferred = b'env:{NODE_SKIP_PLATFORM_CHECK:'
    runtime = (b'...(process.platform==="qnx"?{LD_LIBRARY_PATH:process.env.LD_LIBRARY_PATH,'
               b'CHROME_EXE_PATH:process.env.CHROME_EXE_PATH,TMPDIR:process.env.TMPDIR}:{}),')
    for prefix in [marker, deferred]:
        if original.count(prefix) != 1:
            raise ValueError('Unexpected Code 1.88.1 debug helper environment')
        original = original.replace(prefix, b'env:{' + runtime + prefix[5:])
    path.write_bytes(original)
