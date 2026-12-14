"""Run Electron 28's Browser invocation code with simulated Navigator receipts."""
from pathlib import Path
import subprocess
import tempfile

source = Path('.work/chromium-build/src/electron/shell/common/platform_util_qnx.cc').read_text()
start = source.index('std::string OpenBrowserOnChannel(')
end = source.index('}  // namespace', start)
assert 'if (url.SchemeIsHTTPOrHTTPS())' in source
assert 'base::BindOnce(&OpenBrowser, url.spec())' in source

fixture = r'''
#include <atomic>
#include <cassert>
#include <string>
namespace base {
struct TimeDelta {
  int ms;
  int InMillisecondsRoundedUp() const { return ms; }
  bool operator<=(TimeDelta other) const { return ms<=other.ms; }
};
TimeDelta Seconds(int s){return {s*1000};}
int clock_ms;
struct TimeTicks {
  int ms;
  static TimeTicks Now(){return {clock_ms};}
  TimeTicks operator+(TimeDelta d) const {return {ms+d.ms};}
  TimeDelta operator-(TimeTicks d) const {return {ms-d.ms};}
};
}
enum { BPS_SUCCESS, NAVIGATOR_INVOKE_TARGET_RESULT };
enum Mode { accepted, rejected, timeout, send_failure, channel_failure, init_failure } mode;
struct navigator_invoke_invocation_t {} request;
struct bps_event_t {} event;
std::string id, target, action, uri;
int sessions, invocations, sent, events;
int bps_initialize(){if(mode==init_failure)return -1; ++sessions;return 0;}
void bps_shutdown(){--sessions;}
int navigator_request_events(int){return mode==channel_failure?-1:0;}
int navigator_invoke_invocation_create(navigator_invoke_invocation_t** r){*r=&request;++invocations;return 0;}
void navigator_invoke_invocation_destroy(navigator_invoke_invocation_t* r){assert(r==&request);--invocations;}
#define SETTER(key) int navigator_invoke_invocation_set_##key(navigator_invoke_invocation_t*,const char* v){key=v;return 0;}
SETTER(id)
SETTER(target)
SETTER(action)
SETTER(uri)
int navigator_invoke_invocation_send(navigator_invoke_invocation_t*){++sent;return mode==send_failure?-1:0;}
int navigator_get_domain(){return 42;}
int bps_get_event(bps_event_t** e,int ms){
  assert(ms>0 && ms<=10000);
  ++events;
  if(mode==timeout){base::clock_ms+=ms;*e=nullptr;}
  else {*e=&event;++base::clock_ms;}
  return 0;
}
int bps_event_get_domain(bps_event_t*){return events==1?0:42;}
int bps_event_get_code(bps_event_t*){return events==2?0:NAVIGATOR_INVOKE_TARGET_RESULT;}
const char* navigator_event_get_id(bps_event_t*){return events==3?"9999":id.c_str();}
const char* navigator_event_get_err(bps_event_t*){return mode==rejected?"failed":nullptr;}
'''
checks = r'''
int main(){
  std::string previous;
  for(auto test : {accepted, rejected, timeout, send_failure, channel_failure, init_failure}){
    mode=test;
    events=sent=0;
    const std::string url="https://example.org/a%20b?x=1&y=2#fragment";
    auto error=OpenBrowser(url);
    assert(error.empty()==(mode==accepted));
    assert(error.find(url)==std::string::npos);
    assert(sessions==0 && invocations==0);
    if(mode==channel_failure||mode==init_failure){assert(!sent);continue;}
    assert(sent==1 && target=="sys.browser" && action=="bb.action.OPEN");
    assert(uri==url && id!=previous && id.find_first_not_of("0123456789")==std::string::npos);
    previous=id;
    if(mode==accepted||mode==rejected)assert(events==4);
    if(mode==timeout)assert(events==1);
  }
}
'''
with tempfile.TemporaryDirectory() as temp:
    file=Path(temp)/'browser.cc'
    file.write_text(fixture+source[start:end]+checks)
    exe=file.with_suffix('')
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',file,'-o',exe],check=True)
    subprocess.run([exe],check=True)
print('sys.browser handoff, URI preservation, receipt matching, timeout and cleanup passed')
