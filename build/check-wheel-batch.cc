// c++ -std=c++17 -I.work/chromium-build/src build/check-wheel-batch.cc -o out/check-wheel-batch
#include "ui/ozone/platform/qnx_screen/qnx_wheel_batch.h"
#include "ui/ozone/platform/qnx_screen/qnx_pad_pointer.h"
#include <cassert>
#include <climits>
#include <vector>

int main() {
  using Batch = ui::QnxWheelBatch<int>;
  Batch batch;
  assert(!batch.pending());
  std::vector<Batch> events;
  auto queue = [&](Batch next) {
    if (!batch.Append(next)) {
      events.push_back(batch);
      batch = next;
    }
  };
  for (int i = 0; i < 120; ++i)
    queue({4, 150, 300, 0, -2, false});
  assert(events.empty() && batch.dy == -240);
  queue({4, 150, 300, 0, 3, false});
  queue({4, 151, 300, 0, 5, false});
  queue({5, 151, 300, 0, 5, false});
  queue({5, 151, 300, 0, 5, true});
  queue({5, 151, 300, 3, 0, true});
  assert(events.size() == 5 && events[0].dy == -240 && events[1].dy == 3);
  assert(batch.dx == 3 && batch.dy == 0);
  assert(batch.Append({5, 151, 300, 509, 0, true}));
  assert(!batch.Append({5, 151, 300, 1, 0, true}));
  assert(batch.dx == 512);
  assert(!batch.Append({5, 151, 300, INT_MAX, 0, true}));
  assert(batch.dx == 512);

  constexpr int64_t wall = 1700000000000;
  auto delayed = [](int64_t age) {
    return ui::QnxGestureTime((wall - age) * 1000000, wall, 80000);
  };
  assert(delayed(0) == 80000 && delayed(3000) == 77000);
  assert(delayed(-25) == 80000 && delayed(70000) == 80000);
  assert(ui::QnxGestureTime(0, wall, 80000) == 80000);
  ui::QnxPadPointer pad;
  using A = ui::QnxPadPointer::Action;
  pad.Begin(3, 20, 1600, delayed(2100));
  assert(pad.End(3, delayed(1200)) == A::kNone);
  pad.Begin(4, 20, 1600, delayed(1100));
  assert(pad.End(4, delayed(1010)) == A::kTap);
  ui::QnxScreenSwipe swipe;
  using R = ui::QnxScreenSwipe::Result;
  swipe.Begin(8, 20, 200, delayed(1200));
  assert(swipe.Move(8, 20, 175, delayed(600)) == R::kTouch);
  swipe.Begin(9, 20, 200, delayed(400));
  assert(swipe.Move(9, 20, 175, delayed(360)) == R::kStartWheel);
  assert(swipe.End(9) == R::kConsumed);
}
