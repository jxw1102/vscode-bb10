"""Exercise Code's activation branch and Chromium's real ack deduplication."""
from pathlib import Path
import subprocess
import tempfile

viz = Path('.work/chromium-build/src/components/viz/service')
support = (viz/'frame_sinks/compositor_frame_sink_support.cc').read_text()
surface = (viz/'surfaces/surface.cc').read_text()
start = support.index('    case Surface::QueueFrameResult::ACCEPTED_ACTIVE:')
branch = support[start:support.index('      break;', start)]
start = surface.index('void Surface::FrameData::SendAckIfNeeded(')
ack = surface[start:surface.index('\n}', start)+2]
fixture = r'''
#include <cassert>
#include <cstdlib>
#include <cstdio>
#define BUILDFLAG(flag) 1
struct SurfaceClient {
    int acks = 0;
    void SendCompositorFrameAck() { ++acks; }
};
struct Surface {
    enum class QueueFrameResult { ACCEPTED_ACTIVE, ACCEPTED_PENDING };
    struct FrameData {
        bool frame_acked = false;
        void SendAckIfNeeded(SurfaceClient*);
    } frame;
    SurfaceClient client;
    bool HasUnackedActiveFrame() { return !frame.frame_acked; }
    void SendAckToClient() { frame.SendAckIfNeeded(&client); }
};
''' + ack + r'''
void submit(Surface* current_surface, bool is_root_, Surface::QueueFrameResult result) {
    switch (result) {
    case Surface::QueueFrameResult::ACCEPTED_PENDING: break;
''' + branch + r'''
        break;
    }
}
int main() {
    using Result = Surface::QueueFrameResult;
    for (int i = 0; i < 16; ++i) {
        const bool code = i & 1, root = i & 2, active = i & 4, prior = i & 8;
        if (code) setenv("BB10_CODE_INPUT_HEALTH", "1", 1);
        else unsetenv("BB10_CODE_INPUT_HEALTH");
        Surface s;
        if (prior) s.SendAckToClient();
        submit(&s, root, active ? Result::ACCEPTED_ACTIVE : Result::ACCEPTED_PENDING);
        assert(s.client.acks == (prior || (code && !root && active)));
        s.SendAckToClient(); // deferred display callback
        assert(s.client.acks == 1);
    }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'activation'
    subprocess.run(['c++', '-std=c++17', '-x', 'c++', '-', '-o', exe],
                   input=fixture, text=True, check=True)
    subprocess.run([exe], check=True)
print('Passed activation, pending, root, prior acknowledgement and deferred draw checks')
