"""Install the BB10 mouse latch in the packaged 1.88.1 strip and main process."""
from pathlib import Path
from bb10_window import replace_once

PORT = Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1'


def add_mouse_hold(data):
    data = replace_once(data, "'End','Delete','F5']", "'End','Delete','Hold']")
    data = replace_once(data, "'End','Del','F5']", "'End','Del','']")
    data = replace_once(data, 'let mouse = false;', 'let mouse = false;\n' + (PORT/'hold-left.js').read_text())
    data = replace_once(data, "if (key === 'Mode') {\n            button.style.position",
                        "if (key === 'Hold') installHold(button);\n"
                        "        if (key === 'Mode') {\n            button.style.position")
    data = replace_once(data, "mouse = !mouse;", "mouse = !mouse; setHold(false);")
    data = replace_once(data, '} else if (index < modifierBits.length)',
                        "} else if (key === 'Hold') setHold(!held);\n"
                        "            else if (index < modifierBits.length)")
    return data


def adapt_controls(app, data):
    data = add_mouse_hold(data)
    main = app/'out/vs/code/electron-main/main.js'
    main.write_bytes(add_mouse_hold_main(main.read_bytes()))
    return data


def add_mouse_hold_main(js):
    js = replace_once(js, "key === 'PadMode' && (mode === 0 || mode === 1)",
                      "(key === 'PadMode' || key === 'PadHold') && (mode === 0 || mode === 1)")
    js = replace_once(js, 'process.env.BB10_PAD_MOUSE = String(mode);', """if (key === 'PadMode') {
                process.env.BB10_PAD_HOLD = '0';
                process.env.BB10_PAD_MOUSE = String(mode);
            } else if (process.env.BB10_PAD_MOUSE === '1') {
                process.env.BB10_PAD_HOLD = String(mode);
            }""")
    js = replace_once(js, 'let lastHeight = 0;', """let lastHeight = 0;
    const releasePad = () => { process.env.BB10_PAD_HOLD = '0'; };
    contents.on('blur', releasePad);
    contents.on('render-process-gone', releasePad);
    contents.once('destroyed', releasePad);""")
    return js
