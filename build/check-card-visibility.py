"""Run Electron 28's BB10 visibility function with simulated native windows."""
from pathlib import Path
import subprocess
import tempfile

source = Path('.work/chromium-build/src/electron/shell/browser/electron_browser_main_parts.cc').read_text()
start = source.index('void ApplyQnxCardVisibility(')
end = source.index('void OnQnxCardVisibility(', start)
assert 'SetQnxScreenVisibilityCallback(&OnQnxCardVisibility)' in source
assert 'SetQnxScreenVisibilityCallback(nullptr)' in source

fixture = r'''
#include <cassert>
#include <functional>
#include <memory>
#include <vector>
namespace content {
enum class Visibility { HIDDEN, VISIBLE, OCCLUDED };
}
using V = content::Visibility;
namespace base {
template<class T> struct WeakPtr {
  std::weak_ptr<T> value;
  operator bool() const { return !value.expired(); }
  T* operator->() const { return value.lock().get(); }
};
template<class T> struct NoDestructor {
  T value;
  T& operator*() { return value; }
  T* operator->() { return &value; }
};
}
namespace api {
struct WebContents : std::enable_shared_from_this<WebContents> {
  enum class Type { kBrowserWindow, kOffScreen };
  static inline std::vector<std::shared_ptr<WebContents>> registry;
  static auto GetWebContentsList() {
    std::vector<WebContents*> result;
    for (auto& item : registry) if (item) result.push_back(item.get());
    return result;
  }
  static auto create() { return registry.emplace_back(std::make_shared<WebContents>()); }
  V state = V::VISIBLE;
  Type type = Type::kBrowserWindow;
  bool throttle=true, visible=true, minimized=false, closed=false, destroying=false;
  int updates=0;
  std::function<void()> changed;
  auto GetType() { return type; }
  bool GetBackgroundThrottling() { return throttle; }
  base::WeakPtr<WebContents> GetWeakPtr() { return {weak_from_this()}; }
  auto* owner_window() { return this; }
  auto* GetWebContents() { return this; }
  bool IsClosed() { return closed; }
  bool IsVisible() { return visible; }
  bool IsMinimized() { return minimized; }
  bool IsBeingDestroyed() { return destroying; }
  V GetVisibility() { return state; }
  void UpdateWebContentsVisibility(V next) {
    ++updates;
    state=next;
    if (changed) changed();
  }
};
}
'''
events = Path('.work/chromium-build/src/ui/ozone/platform/qnx_screen/qnx_screen_event_source.cc').read_text()
state = events[events.index('        case NAVIGATOR_WINDOW_ACTIVE:'):events.index('        case NAVIGATOR_KEYBOARD_STATE:')]
fixture += r'''
enum { NAVIGATOR_WINDOW_ACTIVE, NAVIGATOR_WINDOW_STATE };
enum State { NAVIGATOR_WINDOW_FULLSCREEN, NAVIGATOR_WINDOW_THUMBNAIL, NAVIGATOR_WINDOW_INVISIBLE };
State navigator_event_get_window_state(State event) { return event; }
const char* navigator_event_get_groupid(State) { return "code"; }
void QnxKbdLogf(const char*, ...) {}
void screen_destroy_session(void*) {}
void ApplyQnxCardVisibility(bool);
auto GetQnxScreenVisibilityCallback() { return &ApplyQnxCardVisibility; }
bool active = true;
auto GetQnxScreenActiveGroupCallback() { return +[](const char*,bool input){active=input;}; }
struct Input {
  struct {void Reset(){} } swipe_;
  std::vector<int> unnamed_keypad_ids_;
  void *joystick_session_=nullptr;
  struct {void Cancel(){} } pad_;
  bool foreground_=true, pad_down_=false;
  enum { EF_LEFT_MOUSE_BUTTON };
  void PadMouse(int,bool){}
  void dispatch(int code, State event){
    switch(code){
''' + state + r'''
    }
  }
};
'''
checks = r'''
int main() {
  using Page = api::WebContents;
  auto editor=Page::create(), hidden=Page::create(), background=Page::create();
  auto offscreen=Page::create(), minimized=Page::create(), closing=Page::create();
  auto second=Page::create(), third=Page::create();
  hidden->state=V::HIDDEN;
  background->throttle=false;
  offscreen->type=Page::Type::kOffScreen;
  minimized->minimized=true;
  closing->destroying=true;
  Page::create();
  editor->changed=[] { Page::registry.back().reset(); };
  ApplyQnxCardVisibility(true);
  ApplyQnxCardVisibility(false);
  ApplyQnxCardVisibility(false);
  assert(editor->state==V::HIDDEN && editor->updates==1);
  assert(second->state==V::HIDDEN && third->state==V::HIDDEN);
  second->visible=false;
  third->closed=true;
  ApplyQnxCardVisibility(true);
  ApplyQnxCardVisibility(true);
  assert(editor->state==V::VISIBLE && editor->updates==2);
  assert(second->updates==1 && third->updates==1);
  for(auto page : {hidden,background,offscreen,minimized,closing}) assert(!page->updates);
  ApplyQnxCardVisibility(false);
  ApplyQnxCardVisibility(true);
  assert(editor->updates==4 && editor->state==V::VISIBLE);
  Input input;
  input.pad_down_=true;
  input.dispatch(NAVIGATOR_WINDOW_STATE,NAVIGATOR_WINDOW_THUMBNAIL);
  assert(!input.foreground_ && !active && !input.pad_down_);
  assert(editor->updates==4 && editor->state==V::VISIBLE);
  input.dispatch(NAVIGATOR_WINDOW_STATE,NAVIGATOR_WINDOW_INVISIBLE);
  assert(!active && editor->state==V::HIDDEN);
  input.dispatch(NAVIGATOR_WINDOW_STATE,NAVIGATOR_WINDOW_THUMBNAIL);
  assert(!active && editor->state==V::VISIBLE);
  input.dispatch(NAVIGATOR_WINDOW_ACTIVE,NAVIGATOR_WINDOW_INVISIBLE);
  assert(active && input.foreground_ && editor->updates==6);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp)/'visibility.cc'
    test.write_text(fixture + source[start:end] + checks)
    binary = test.with_suffix('')
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',test,'-o',binary],check=True)
    subprocess.run([binary],check=True)
print('Passed BB10 visible thumbnail, input release, hide, restore, duplicate events, opt-out and window destruction')
