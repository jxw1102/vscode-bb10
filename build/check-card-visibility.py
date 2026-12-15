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
#include <map>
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
state = events[events.index('        case NAVIGATOR_WINDOW_INACTIVE:'):events.index('        case NAVIGATOR_KEYBOARD_STATE:')]
keypad_start = events.index('void QnxScreenEventSource::SetKeypadSessionActive(')
portrait_start = events.index('static void RestorePortraitWindow(')
keypad = events[keypad_start:portrait_start]
portrait = events[portrait_start:events.index('void QnxScreenEventSource::PollEvents()')]
fixture += r'''
enum { NAVIGATOR_WINDOW_ACTIVE, NAVIGATOR_WINDOW_INACTIVE, NAVIGATOR_WINDOW_STATE };
enum { SCREEN_EVENT_MTOUCH_TOUCH, SCREEN_PROPERTY_ZORDER, SCREEN_PROPERTY_ROTATION };
constexpr int NAVIGATOR_TOP_UP = 0;
using screen_context_t = void*;
struct QnxScreenWindow {
  int rotation = 90;
  void* screen_window() { return this; }
};
struct QnxScreenWindowManager {
  QnxScreenWindow window;
  QnxScreenWindow* GetFirstWindow() { return &window; }
};
int rotations = 0;
int flushes = 0;
int angles = 0;
int screen_get_window_property_iv(void* window, int property, int* value) {
  assert(property == SCREEN_PROPERTY_ROTATION);
  *value = static_cast<QnxScreenWindow*>(window)->rotation;
  return 0;
}
int screen_set_window_property_iv(void* window, int property, const int* value) {
  assert(property == SCREEN_PROPERTY_ROTATION);
  static_cast<QnxScreenWindow*>(window)->rotation = *value;
  ++rotations;
  return 0;
}
int screen_flush_context(screen_context_t, int) { return ++flushes; }
int navigator_set_window_angle(int angle) {
  assert(angle == NAVIGATOR_TOP_UP);
  ++angles;
  return 0;
}
''' + portrait + r'''
int touch_sessions = 0;
int session_releases = 0;
int screen_create_session_type(void** session, void* context, int type) {
  assert(context && type==SCREEN_EVENT_MTOUCH_TOUCH);
  *session=&touch_sessions;
  ++touch_sessions;
  return 0;
}
int screen_set_session_property_iv(void*, int property, const int* value) {
  assert(property==SCREEN_PROPERTY_ZORDER && *value==-1);
  return 0;
}
enum State { NAVIGATOR_WINDOW_FULLSCREEN, NAVIGATOR_WINDOW_THUMBNAIL, NAVIGATOR_WINDOW_INVISIBLE };
State navigator_event_get_window_state(State event) { return event; }
const char* navigator_event_get_groupid(State) { return "code"; }
void QnxKbdLogf(const char*, ...) {}
void screen_destroy_session(void* session) { if (session==&touch_sessions) ++session_releases; }
void ApplyQnxCardVisibility(bool);
auto GetQnxScreenVisibilityCallback() { return &ApplyQnxCardVisibility; }
bool active = true;
auto GetQnxScreenActiveGroupCallback() { return +[](const char*,bool input){active=input;}; }
struct Input {
  struct {void Reset(){} } swipe_;
  std::map<int,int> contacts_;
  void CancelContact(int id) { contacts_.erase(id); }
  std::vector<int> unnamed_keypad_ids_;
  void *joystick_session_=nullptr, *keypad_session_=nullptr, *ctx_=this;
  QnxScreenWindowManager manager_;
  QnxScreenWindowManager* window_manager_ = &manager_;
  bool has_touch_keypad_=true;
  void SetKeypadSessionActive(bool);
  struct {void Cancel(){} } pad_;
  bool foreground_=true, pad_down_=false, joystick_down_=false;
  enum { EF_LEFT_MOUSE_BUTTON };
  void PadMouse(int,bool){}
  void dispatch(int code, State event){
    switch(code){
''' + state + r'''
    }
  }
};
''' + keypad.replace('QnxScreenEventSource::', 'Input::')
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
  unsetenv("BB10_PORTRAIT_ONLY");
  RestorePortraitWindow(input.window_manager_, input.ctx_);
  assert(input.manager_.window.rotation == 90 && rotations == 0 && angles == 0);
  setenv("BB10_PORTRAIT_ONLY","1",1);
  input.SetKeypadSessionActive(true);
  assert(input.keypad_session_ && touch_sessions==1);
  input.contacts_[42]=1;
  input.pad_down_=input.joystick_down_=true;
  setenv("BB10_PAD_HOLD","1",1);
  input.dispatch(NAVIGATOR_WINDOW_STATE,NAVIGATOR_WINDOW_THUMBNAIL);
  assert(!input.joystick_down_ && !getenv("BB10_PAD_HOLD"));
  assert(input.contacts_.empty());
  assert(!input.foreground_ && !active && !input.pad_down_);
  assert(!input.keypad_session_ && session_releases==1);
  assert(editor->updates==4 && editor->state==V::VISIBLE);
  input.dispatch(NAVIGATOR_WINDOW_STATE,NAVIGATOR_WINDOW_INVISIBLE);
  assert(!active && editor->state==V::HIDDEN);
  input.dispatch(NAVIGATOR_WINDOW_STATE,NAVIGATOR_WINDOW_THUMBNAIL);
  assert(!active && editor->state==V::VISIBLE);
  input.dispatch(NAVIGATOR_WINDOW_ACTIVE,NAVIGATOR_WINDOW_INVISIBLE);
  assert(active && input.foreground_ && editor->updates==6);
  assert(input.keypad_session_ && touch_sessions==2);
  assert(input.manager_.window.rotation == 0 && rotations == 1 && flushes == 1 && angles == 1);
  input.dispatch(NAVIGATOR_WINDOW_ACTIVE,NAVIGATOR_WINDOW_INVISIBLE);
  assert(touch_sessions==2 && rotations==1 && angles==2);
  input.dispatch(NAVIGATOR_WINDOW_INACTIVE,NAVIGATOR_WINDOW_INVISIBLE);
  assert(!input.keypad_session_ && session_releases==2);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp)/'visibility.cc'
    test.write_text(fixture + source[start:end] + checks)
    binary = test.with_suffix('')
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',test,'-o',binary],check=True)
    subprocess.run([binary],check=True)
print('Passed BB10 visible thumbnail, portrait restoration, keypad session handoff, input release, hide, restore, duplicate events, opt-out and window destruction')
