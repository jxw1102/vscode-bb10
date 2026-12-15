// Feed the real BB10 recognizers and wheel accumulator into a Mac Code workbench.
#include "ui/ozone/platform/qnx_screen/qnx_pad_pointer.h"
#include "ui/ozone/platform/qnx_screen/qnx_wheel_batch.h"
#include <cassert>
#include <cstdio>

int main() {
  using Batch = ui::QnxWheelBatch<int>;
  using R = ui::QnxScreenSwipe::Result;
  using A = ui::QnxPadPointer::Action;
  for (bool horizontal : {false, true}) {
    for (int fingers : {0, 1, 2}) {
      for (int direction : {-1, 1}) {
        ui::QnxScreenSwipe swipe;
        ui::QnxPadPointer pad;
        pad.Configure(720, 720);
        Batch wheel;
        if (!fingers)
          swipe.Begin(5, 360, 360, 0);
        for (int id = 1; id <= fingers; ++id)
          pad.Begin(id, id * 300, 1700, id * 5);
        for (int step = 1; step <= 60; ++step) {
          const int dx = horizontal ? direction * step * 4 : 0;
          const int dy = horizontal ? 0 : direction * step * 4;
          if (!fingers) {
            auto r = swipe.Move(5, 360 + dx, 360 + dy, step * 5);
            if (r == R::kStartWheel || r == R::kWheel)
              assert(wheel.Append({1, swipe.x(), swipe.y(), swipe.delta_x(), swipe.delta_y(), false}));
          }
          for (int id = 1; id <= fingers; ++id) {
            auto action = pad.Move(id, id * 300 + dx, 1700 + dy, fingers == 1 ? 10 + step * 5 : -1);
            if (action == A::kScroll)
              assert(wheel.Append({0, pad.x(), pad.y(), pad.wheel_x(), pad.wheel_y(), true}));
          }
        }
        if (!fingers)
          assert(swipe.End(5) == R::kConsumed);
        for (int id = 1; id <= fingers; ++id)
          assert(pad.End(id, 330 + id, fingers == 1) == A::kNone);
        assert(wheel.dx == (horizontal ? direction * 240 : 0));
        assert(wheel.dy == (horizontal ? 0 : direction * 240));
        assert(wheel.x == 360 && wheel.y == 360);
        std::printf("%d %d\n", wheel.dx, wheel.dy);
      }
    }
  }
  ui::QnxPadPointer keyboard;
  for (int time : {1000, 1200}) {
    keyboard.Begin(1, 200, 1600, time);
    assert(keyboard.End(1, time + 50, true) == A::kNone);
  }
  keyboard.Begin(2, 200, 1600, 1400);
  auto move = [&](int x, int y, int time) {
    assert(keyboard.Move(2, x, y, time) == A::kCaret);
    std::printf("%d %d\n", keyboard.caret_dx(), keyboard.caret_dy());
  };
  move(275, 1600, 1500);
  move(275, 1634, 1600);
  move(238, 1634, 1700);
  move(238, 1599, 1800);
  move(201, 1599, 1900);
}
