"""Compile the actual CC throttle predicate with both BB10 launcher environments."""
from pathlib import Path
import os
import subprocess
import tempfile

source = Path('.work/chromium-build/src/cc/scheduler/scheduler_state_machine.cc').read_text()
start = source.index('bool SchedulerStateMachine::IsDrawThrottled() const {')
end = source.index('\n}', start) + 2
fixture = r'''
#include <cassert>
#include <cstdlib>
#define BUILDFLAG(flag) 1
constexpr int kMaxPendingSubmitFrames = 3;
struct SchedulerStateMachine {
    int pending_submit_frames_ = 0;
    bool IsDrawThrottled() const;
};
''' + source[start:end] + r'''
int main(int argc, char **argv) {
    SchedulerStateMachine scheduler;
    const int limit = atoi(argv[1]);
    for (int i = 0; i < 10; ++i) {
        while (scheduler.pending_submit_frames_ < limit) {
            assert(!scheduler.IsDrawThrottled());
            ++scheduler.pending_submit_frames_;
        }
        assert(scheduler.IsDrawThrottled());
        --scheduler.pending_submit_frames_;
        assert(!scheduler.IsDrawThrottled());
    }
}
'''
with tempfile.TemporaryDirectory() as root:
    exe = Path(root) / 'throttle'
    subprocess.run(['c++', '-std=c++17', '-x', 'c++', '-', '-o', exe],
                   input=fixture, text=True, check=True)
    env = os.environ.copy()
    env.pop('BB10_CODE_INPUT_HEALTH', None)
    subprocess.run([exe, '3'], env=env, check=True)
    env['BB10_CODE_INPUT_HEALTH'] = '1'
    subprocess.run([exe, '1'], env=env, check=True)
print('Passed Code single pending swap, acknowledgement release and other BB10 clients')
