"""Exercise the BB10 keyboard callbacks with and without Code's own layout."""
from pathlib import Path
import subprocess
import tempfile

controller = Path('.work/chromium-build/src/ui/ozone/platform/qnx_screen/qnx_virtual_keyboard_controller.cc')
source = controller.read_text()
start = source.index('void QnxVirtualKeyboardController::UpdateKeyboardHeight(')
end = source.index('void QnxDispatchVirtualKeyboardBpsEvent(', start)
fixture = r'''
#include <cassert>
#include <cstdlib>
#include <vector>
namespace gfx {
struct Rect {
  int top = 0, height = 0;
  Rect() = default;
  Rect(int, int t, int, int h): top(t), height(h) {}
};
}
int scale = 1;
int QnxScreenDeviceScale() { return scale; }
void QnxScreenGetRenderSize(int* w, int* h) { *w = *h = 720 * scale; }
void QnxScreenGetOutputSize(int* w, int* h) { *w = *h = 1440; }
std::vector<int> insets;
void NotifyQnxKeyboardHeight(int height) { insets.push_back(height); }
struct Input {
  std::vector<int> occlusions;
  void SetVirtualKeyboardBounds(gfx::Rect r) { occlusions.push_back(r.height); }
};
struct Observer {
  int top = 720;
  void OnKeyboardVisible(gfx::Rect r) { top = r.top; }
  void OnKeyboardHidden() { top = 720; }
};
struct QnxVirtualKeyboardController {
  int keyboard_height_px_ = 0;
  Input* input_method_;
  Observer observers_[1];
  void NotifyVisible();
  void NotifyHidden();
  void UpdateKeyboardHeight(int);
};
''' + source[start:end] + r'''
int main() {
  for (int mode : {0,1,2}) {
    const bool code = mode != 0;
    scale = mode == 2 ? 2 : 1;
    if (code) setenv("BB10_CODE_RUNTIME", "/fixture", 1);
    else unsetenv("BB10_CODE_RUNTIME");
    Input input;
    QnxVirtualKeyboardController controller;
    controller.input_method_ = &input;
    insets.clear();
    // Navigator can announce before BPS supplies the first height.
    controller.NotifyVisible();
    for (int height : {144,360,144}) {
      controller.UpdateKeyboardHeight(height);
      controller.NotifyVisible();
      assert(controller.observers_[0].top == (720-height/2)*scale);
    }
    controller.NotifyHidden();
    assert(controller.observers_[0].top == 720);
    assert(insets == std::vector<int>({72,180,72,0}));
    if (code) assert(input.occlusions.empty());
    else assert(input.occlusions == std::vector<int>({240,72,180,72,0}));
  }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'keyboard'
    subprocess.run(['c++','-std=c++17','-x','c++','-','-o',exe],input=fixture,text=True,check=True)
    subprocess.run([exe],check=True)
print('Passed Code keyboard layout and standard Electron keyboard occlusion checks')
