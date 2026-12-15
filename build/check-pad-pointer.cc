// c++ -std=c++17 -I.work/chromium-build/src build/check-pad-pointer.cc -o out/check-pad-pointer
#include "ui/ozone/platform/qnx_screen/qnx_pad_pointer.h"
#include "ui/ozone/platform/qnx_screen/qnx_screen_sizes.h"
#include <cassert>
int main() {
  ui::QnxPadPointer p;
  using A = ui::QnxPadPointer::Action;
  p.Configure(720, 720);
  p.Begin(0, 100, 1600, 10);
  assert(p.Move(0, 106, 1604) == A::kNone);
  assert(p.End(0, 120) == A::kTap);
  p.Begin(1, 200, 1700, 180);
  p.Key(200);
  assert(p.End(1, 260) == A::kNone);
  p.Begin(2, 200, 1700, 300);
  assert(p.Move(2, 460, 1900) == A::kNone);
  p.Begin(3, 200, 1700, 600);
  assert(p.Move(3, 240, 1710) == A::kMotion);
  assert(p.x() == 373 && p.y() == 367);
  assert(p.Move(3, 241, 1710) == A::kNone);
  assert(p.Move(3, 242, 1710) == A::kMotion);
  assert(p.x() == 374 && p.y() == 367);
  assert(p.Move(3, 240, 1710) == A::kMotion);
  assert(p.x() == 373);
  p.Move(3, 340, 1720);
  assert(p.x() == 423 && p.y() == 377);
  assert(p.End(3, 890) == A::kNone);
  p.Begin(4, 200, 1700, 1000);
  assert(p.End(4, 1700) == A::kNone);
  p.Begin(5, 200, 1600, 1800);
  p.Begin(6, 201, 1620, 1900);
  assert(p.End(5, 1950) == A::kNone && p.End(6, 1970) == A::kContext);
  // Test sparse ids, drift during a tap, reverse release and no click after a swipe.
  p.Begin(99, 40, 1660, 2000);
  p.Begin(42, 300, 1640, 2020);
  assert(p.Move(42, 304, 1638) == A::kNone);
  assert(p.End(42, 2050) == A::kNone);
  assert(p.End(99, 2080) == A::kContext);
  assert(p.End(99, 2090) == A::kNone);
  p.Begin(99, 40, 1660, 2200);
  p.Begin(42, 300, 1640, 2220);
  assert(p.Move(42, 300, 1620) == A::kNone);
  assert(p.Move(99, 40, 1640) == A::kScroll);
  assert(p.wheel_y() == -20 && p.wheel_x() == 0);
  assert(p.Move(99, 40, 1650) == A::kScroll && p.wheel_y() == 5);
  assert(p.End(42, 2280) == A::kNone);
  assert(p.Move(99, 130, 1760) == A::kNone);
  assert(p.End(99, 2300) == A::kNone);
  p.Begin(0, 55, 1520, 2400);
  p.Begin(1, 200, 1560, 2410);
  assert(p.Move(0, 115, 1522) == A::kScroll);
  assert(p.wheel_x() == 30 && p.wheel_y() == 0);
  p.Key(2420);
  assert(p.End(0, 2500) == A::kNone && p.End(1, 2510) == A::kNone);
  assert(p.x() == 423 && p.y() == 377);
  p.Begin(33, 330, 1600, 3000);
  assert(p.Move(33, 340, 1594) == A::kNone);
  assert(p.End(33, 3100) == A::kTap);
  assert(p.x() == 423 && p.y() == 377);
  p.Relative(10000, -10000);
  assert(p.x() == 719 && p.y() == 0);
  ui::QnxScreenSwipe swipe;
  using R = ui::QnxScreenSwipe::Result;
  // Check physical output coordinates on Classic, legacy and native Passport.
  for (int panel : {720, 1440}) {
    const char* size = panel == 720 ? "720" : "1440";
    setenv("QNX_SCREEN_OUTPUT_WIDTH", size, 1);
    setenv("QNX_SCREEN_OUTPUT_HEIGHT", size, 1);
    setenv("QNX_SCREEN_WIDTH", "720", 1);
    setenv("QNX_SCREEN_HEIGHT", "720", 1);
    for (int scale = 1; scale <= panel / 720; ++scale) {
      if (scale == 2) setenv("BB10_CODE_PANEL_2X", "1", 1);
      else unsetenv("BB10_CODE_PANEL_2X");
      int width, height, x, y;
      ui::QnxScreenGetRenderSize(&width, &height);
      assert(width == 720 * scale && height == width);
      ui::QnxScreenMapOutputToRender(panel - 1, panel / 2, &x, &y);
      assert(x == width - 1 && y == height / 2);
    }
  }
  ui::QnxPadPointer native;
  native.Configure(1440, 1440, 2);
  native.Begin(3, 200, 1700, 600);
  assert(native.Move(3, 240, 1710) == A::kMotion);
  assert(native.x()/2 == 373 && native.y()/2 == 367);
  ui::QnxScreenSwipe scaled;
  scaled.SetScale(2);
  scaled.Begin(1, 300, 980, 0);
  assert(scaled.Move(1, 300, 969, 20) == R::kTouch);
  assert(scaled.Move(1, 300, 939, 40) == R::kStartWheel);
  assert(scaled.delta_y() == -20);
  assert(scaled.Move(1, 300, 938, 60) == R::kWheel);
  assert(scaled.delta_y() == -1);
  swipe.Begin(1, 150, 490, 0);
  assert(swipe.Move(1, 150, 495, 60) == R::kTouch);
  assert(swipe.End(1) == R::kTouch);
  swipe.Begin(1, 150, 490, 200);
  assert(swipe.Move(1, 151, 470, 240) == R::kStartWheel);
  assert(swipe.delta_y() == -20 && swipe.y() == 490);
  assert(swipe.Move(1, 151, 434, 280) == R::kWheel);
  assert(swipe.delta_y() == -36);
  assert(swipe.End(1) == R::kConsumed);
  swipe.Begin(0, 100, 140, 400);
  assert(swipe.Move(0, 100, 200, 520) == R::kStartWheel);
  assert(swipe.delta_y() == 60);
  assert(swipe.End(0) == R::kConsumed);
  swipe.Begin(1, 150, 490, 700);
  assert(swipe.Move(1, 150, 350, 1400) == R::kTouch);
  swipe.Begin(1, 150, 490, 1600);
  assert(swipe.Move(1, 180, 480, 1700) == R::kStartWheel);
  assert(swipe.delta_x() == 30 && swipe.delta_y() == 0);
  assert(swipe.Move(1, 180, 420, 1710) == R::kConsumed);
  assert(swipe.Move(1, 165, 400, 1720) == R::kWheel);
  assert(swipe.delta_x() == -15 && swipe.delta_y() == 0);
  assert(swipe.End(1) == R::kConsumed);
  p.Begin(4, 450, 1600, 4000);
  assert(p.Move(4, 468, 1603, 4010) == A::kNone);
  p.Key(4020);
  assert(p.Move(4, 500, 1600, 4200) == A::kNone);
  p.Begin(5, 450, 1600, 4200);
  assert(p.Move(5, 500, 1600, 4200) == A::kNone);
  p.Begin(6, 450, 1600, 4400);
  assert(p.Move(6, 500, 1600, 4450) == A::kScroll);
  assert(p.wheel_x() == 50 && !p.wheel_y());
  assert(p.End(6, 4500, true) == A::kNone);

  auto tap = [&](int t) {
    p.Begin(1, 200, 1650, t);
    assert(p.End(1, t + 60, true) == A::kNone);
  };
  tap(5000);
  tap(5200);
  p.Begin(2, 200, 1650, 5450);
  assert(p.Move(2, 222, 1651, 5500) == A::kNone);
  assert(p.Move(2, 278, 1651, 5550) == A::kCaret && p.caret_dx() == 2);
  assert(p.Move(2, 235, 1651, 5600) == A::kCaret && p.caret_dx() == -1);
  assert(p.Move(2, 234, 1617, 5650) == A::kCaret && p.caret_dy() == -1);
  assert(p.End(2, 5700, true) == A::kNone);
  p.Begin(3, 200, 1650, 7800);
  assert(p.Move(3, 200, 1684, 7900) == A::kCaret && p.caret_dy() == 1);
  assert(p.End(3, 7950, true) == A::kNone);
  p.Begin(4, 200, 1650, 10450);
  assert(p.Move(4, 200, 1690, 10500) == A::kScroll);
  p.End(4, 10510, true);
  tap(11000);
  tap(11150);
  p.Key(11250);
  p.Begin(2, 200, 1650, 11700);
  assert(p.Move(2, 250, 1650, 11750) == A::kScroll);
  p.End(2, 11800, true);
  tap(12000);
  tap(12500);
  p.Begin(1, 200, 1650, 12600);
  assert(p.Move(1, 240, 1650, 12630) == A::kScroll);
  p.End(1, 12640, true);
  // A tap on the screen, a mode change or a second contact cancels caret mode.
  for (int reason = 0; reason < 3; ++reason) {
    const int time = 13000 + reason * 1000;
    tap(time);
    tap(time + 160);
    if (reason == 0) {
      p.TouchTarget(230, 350);
    } else if (reason == 1) {
      p.Cancel();
    } else {
      p.Begin(1, 200, 1650, time + 300);
      p.Begin(2, 300, 1650, time + 330);
      p.End(2, time + 360, true);
      p.End(1, time + 390, true);
    }
    p.Begin(1, 200, 1650, time + 400);
    assert(p.Move(1, 245, 1650, time + 450) == A::kScroll);
    p.End(1, time + 500, true);
  }
}
