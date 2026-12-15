"""Replay a Passport editor focus that arrives without a show-IME request."""
from pathlib import Path
import subprocess
import tempfile

source = Path('.work/chromium-build/src/ui/ozone/platform/qnx_screen/qnx_input_method.cc').read_text()
start = source.index('void QnxInputMethod::OnTextInputTypeChanged')
end = source.index('void QnxInputMethod::OnDidChangeFocusedClient', start)
fixture = r'''
#include <cassert>
#include <cstdlib>
enum { TEXT_INPUT_MODE_NONE, TEXT_INPUT_MODE_TEXT };
struct TextInputClient {
    int mode = TEXT_INPUT_MODE_TEXT;
    int GetTextInputMode() { return mode; }
};
struct InputMethodBase {
    void OnTextInputTypeChanged(TextInputClient*) {}
};
struct QnxInputMethod : InputMethodBase {
    bool visible = false, focused = true, none = false;
    bool IsTextInputClientFocused(TextInputClient*) { return focused; }
    QnxInputMethod* GetVirtualKeyboardController() { return this; }
    bool IsTextInputTypeNone() { return none; }
    void DismissVirtualKeyboard() { visible = false; }
    void DisplayVirtualKeyboard() { visible = true; }
    bool IsKeyboardVisible() { return visible; }
    void OnTextInputTypeChanged(TextInputClient*);
};
''' + source[start:end] + r'''
int main() {
    QnxInputMethod ime;
    TextInputClient field;
    unsetenv("BB10_OBSIDIAN_INPUT");
    ime.OnTextInputTypeChanged(&field);
    assert(!ime.visible);
    setenv("BB10_OBSIDIAN_INPUT","1",1);
    ime.focused = false;
    ime.OnTextInputTypeChanged(&field);
    assert(!ime.visible);
    ime.focused = true;
    field.mode = TEXT_INPUT_MODE_NONE;
    ime.OnTextInputTypeChanged(&field);
    assert(!ime.visible);
    field.mode = TEXT_INPUT_MODE_TEXT;
    ime.OnTextInputTypeChanged(&field);
    assert(ime.visible);
    ime.none = true;
    ime.OnTextInputTypeChanged(&field);
    assert(!ime.visible);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'focus'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True)
print('Passed Obsidian first focus, IME opt-out, blur and shared runtime isolation')

controller = Path('.work/chromium-build/src/ui/ozone/platform/qnx_screen/qnx_virtual_keyboard_controller.cc').read_text()
events = controller[controller.index('void QnxVirtualKeyboardController::HandleBpsEvent'):controller.index('void QnxVirtualKeyboardController::UpdateKeyboardOptions')]
display = controller[controller.index('bool QnxVirtualKeyboardController::DisplayVirtualKeyboard'):controller.index('void QnxVirtualKeyboardController::AddObserver')]
keyboard = r'''
#include <cassert>
#include <cstdlib>
#include <cstdio>
#define FROM_HERE 0
#define QnxVkLogf(...)
namespace base { int Milliseconds(int n) { return n; } }
enum { BPS_SUCCESS, VIRTUALKEYBOARD_EVENT_VISIBLE, VIRTUALKEYBOARD_EVENT_INFO,
       VIRTUALKEYBOARD_EVENT_HIDDEN, NAVIGATOR_KEYBOARD_STATE, NAVIGATOR_KEYBOARD_POSITION,
       NAVIGATOR_KEYBOARD_OPENED, NAVIGATOR_KEYBOARD_CLOSED, TEXT_INPUT_TYPE_NONE,
       TEXT_INPUT_MODE_NONE };
struct bps_event_t { int code; };
int bps_event_get_domain(bps_event_t*) { return 1; }
int bps_event_get_code(bps_event_t* e) { return e->code; }
int virtualkeyboard_get_domain() { return 1; }
int navigator_get_domain() { return 2; }
int virtualkeyboard_event_get_height(bps_event_t*) { return 144; }
int virtualkeyboard_get_height(int* height) { *height = 144; return BPS_SUCCESS; }
int navigator_event_get_keyboard_state(bps_event_t*) { return 0; }
int navigator_event_get_keyboard_position(bps_event_t*) { return 0; }
void QnxScreenGetRenderSize(int*,int*) {}
void QnxScreenGetOutputSize(int*,int*) {}
int requests = 0, hides = 0;
void virtualkeyboard_show() { ++requests; }
void virtualkeyboard_hide() { ++hides; }
struct Input {
    Input* GetTextInputClient() { return this; }
    int GetTextInputType() { return 1; }
    int GetTextInputMode() { return 1; }
};
struct QnxVirtualKeyboardController {
    struct Timer {
        bool running = false;
        bool IsRunning() { return running; }
        void Stop() { running = false; }
        template<class T> void Start(int,int ms,T*,void(T::*)()) {
            assert(ms==300); running=true;
        }
    } show_retry_;
    bool visible_ = false;
    int keyboard_height_px_ = 0, inset = 0;
    Input input;
    Input* input_method_ = &input;
    void HandleBpsEvent(bps_event_t*);
    bool DisplayVirtualKeyboard();
    void RetryShow();
    void DismissVirtualKeyboard();
    void UpdateKeyboardOptions() {}
    void UpdateKeyboardHeight(int h) { keyboard_height_px_ = h / 2; }
    void NotifyVisible() { inset = keyboard_height_px_; }
    void NotifyHidden() { inset = 0; }
};
''' + events + display + r'''
int main() {
    setenv("BB10_OBSIDIAN_INPUT","1",1);
    QnxVirtualKeyboardController vk;
    bps_event_t info{VIRTUALKEYBOARD_EVENT_INFO}, shown{VIRTUALKEYBOARD_EVENT_VISIBLE},
                hidden{VIRTUALKEYBOARD_EVENT_HIDDEN};
    vk.DisplayVirtualKeyboard();
    vk.HandleBpsEvent(&info);
    assert(vk.inset == 0 && !vk.visible_ && vk.show_retry_.IsRunning());
    vk.show_retry_.Stop();
    vk.RetryShow();
    assert(requests == 2 && vk.inset == 0);
    vk.HandleBpsEvent(&shown);
    assert(vk.visible_ && vk.inset == 72);
    vk.HandleBpsEvent(&hidden);
    vk.HandleBpsEvent(&info);
    assert(!vk.visible_ && vk.inset == 0);
    vk.DisplayVirtualKeyboard();
    vk.DismissVirtualKeyboard();
    assert(!vk.show_retry_.IsRunning() && hides == 1 && vk.inset == 0);
    vk.DisplayVirtualKeyboard();
    vk.HandleBpsEvent(&shown);
    assert(!vk.show_retry_.IsRunning() && vk.inset == 72);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'visibility'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=keyboard,text=True,check=True)
    subprocess.run([exe],check=True)
print('Passed delayed visibility, retained height, show retry, blur and reopening')
