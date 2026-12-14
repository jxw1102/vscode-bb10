// Feed the real BB10 recognizers and wheel accumulator into a Mac Code workbench.
#include "ui/ozone/platform/qnx_screen/qnx_pad_pointer.h"
#include "ui/ozone/platform/qnx_screen/qnx_wheel_batch.h"
#include <cassert>
#include <cstdio>

int main() {
  using Batch = ui::QnxWheelBatch<int>;
  using R = ui::QnxScreenSwipe::Result;
  using A = ui::QnxPadPointer::Action;
  ui::QnxScreenSwipe swipe;
  ui::QnxPadPointer pad;
  pad.Configure(720, 720);
  for (int direction : {-1, 1}) {
    Batch touch, keys;
    swipe.Begin(5, 360, 360, 0);
    pad.Begin(10, 200, 1700, 0);
    pad.Begin(11, 400, 1700, 10);
    for (int step = 1; step <= 60; ++step) {
      auto r = swipe.Move(5, 360, 360 + direction * step * 4, step * 5);
      if (r == R::kStartWheel || r == R::kWheel)
        assert(touch.Append({1, swipe.x(), swipe.y(), 0, swipe.delta(), false}));
      for (int id : {10, 11}) {
        auto action = pad.Move(id, id == 10 ? 200 : 400, 1700 + direction * step * 4);
        if (action == A::kScroll)
          assert(keys.Append({0, pad.x(), pad.y(), pad.wheel_x(), pad.wheel_y(), true}));
      }
    }
    assert(swipe.End(5) == R::kConsumed);
    assert(pad.End(10, 330) == A::kNone && pad.End(11, 345) == A::kNone);
    assert(touch.dy == direction * 240 && keys.dy == touch.dy);
    assert(keys.x == touch.x && keys.y == touch.y);
    std::printf("%d %d\n", touch.dy, keys.dy);
  }
}
