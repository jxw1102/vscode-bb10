"""Replay QNX rotating-buffer damage and immediate/deferred surface activation."""
from pathlib import Path
import subprocess
import tempfile

root = Path('.work/chromium-build/src')
canvas = (root / 'ui/ozone/platform/qnx_screen/qnx_screen_surface_factory.cc').read_text()
support = (root / 'components/viz/service/frame_sinks/compositor_frame_sink_support.cc').read_text()
tracker = canvas[canvas.index('class QnxBufferDamage'):canvas.index('class QnxScreenCanvas')]
start = support.index('  if (getenv("BB10_OBSIDIAN_INPUT") && surface->HasUnackedActiveFrame())')
hook = support[start:support.index('#endif', start)]
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
using screen_buffer_t = int;
namespace gfx {
struct Rect {
  int x=0, y=0, r=0, b=0;
  bool empty() const { return x>=r || y>=b; }
  void Intersect(Rect a) {
    x=std::max(x,a.x); y=std::max(y,a.y);
    r=std::min(r,a.r); b=std::min(b,a.b);
  }
  void Union(Rect a) {
    if (a.empty()) return;
    if (empty()) { *this=a; return; }
    x=std::min(x,a.x); y=std::min(y,a.y);
    r=std::max(r,a.r); b=std::max(b,a.b);
  }
};
}
''' + tracker + r'''
struct Surface {
  bool pending = true;
  int acks = 0;
  bool HasUnackedActiveFrame() { return pending; }
  void SendAckToClient() { assert(pending); pending=false; ++acks; }
};
void activated(Surface* surface) {
''' + hook + r'''
}
int main() {
  Surface frame;
  unsetenv("BB10_OBSIDIAN_INPUT");
  activated(&frame);
  assert(frame.acks==0);
  setenv("BB10_OBSIDIAN_INPUT","1",1);
  for(int n=1;n<=20;++n) {
    frame.pending=true;
    activated(&frame);
    if(frame.HasUnackedActiveFrame()) frame.SendAckToClient();
    assert(frame.acks==n);
  }
  std::mt19937 rng(44);
  QnxBufferDamage history;
  constexpr int w=80,h=55;
  std::vector<int> pixels(w*h);
  std::vector<int> back[4];
  int partial=0;
  for(int frame=1;frame<=2000;++frame) {
    if(frame%91==0) history=QnxBufferDamage();
    int id=frame%79==0 ? 3 : 1 + rng()%2;
    if(back[id].empty() || frame%91==0) back[id].assign(w*h,-1);
    int x=int(rng()%w), y=int(rng()%h);
    gfx::Rect damage{x,y,x+int(rng()%15),y+int(rng()%12)};
    if(frame%71==0) damage={0,0,w,h};
    for(int j=damage.y;j<std::min(h,damage.b);++j)
      for(int i=damage.x;i<std::min(w,damage.r);++i) pixels[j*w+i]=frame;
    auto area=history.CopyArea(id,{0,0,w,h},damage);
    if((area.r-area.x)*(area.b-area.y)<w*h) ++partial;
    for(int j=area.y;j<area.b;++j)
      for(int i=area.x;i<area.r;++i) back[id][j*w+i]=pixels[j*w+i];
    assert(back[id]==pixels);
  }
  assert(partial>1400);
  printf("Passed single activation acknowledgement and 2000 buffer comparisons (%d partial)\n",partial);
}
'''
with tempfile.TemporaryDirectory() as temp:
    exe = Path(temp) / 'render'
    subprocess.run(['c++', '-std=c++17', '-x', 'c++', '-', '-o', exe],
                   input=fixture, text=True, check=True)
    subprocess.run([exe], check=True)
