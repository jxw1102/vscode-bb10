// c++ -std=c++17 -pthread -Ibuild/test-screen -I.work/chromium-build/src build/check-cursor-layer.cc -o out/check-cursor-layer
#include "ui/ozone/platform/qnx_screen/qnx_cursor_layer.h"

int main() {
  for (bool large : {true, false}) {
    Display screen;
    display = &screen;
    {
      ui::QnxCursorLayer cursor;
      cursor.Move("code", 30, 50, large);
      auto first = screen.Wait(1);
      assert(screen.worker != std::this_thread::get_id());
      assert(first.visible && first.x == 29 && first.y == 49);
      assert(first.source_width == 32 && first.source_height == 44);
      assert(first.width == (large ? 20 : 14) && first.height == (large ? 28 : 20));
      assert(screen.pixels[0][3] == 0 && screen.pixels[16][8*4+3] == 255);
      // The worker is inside screen_post_window throughout this burst.
      for (int i = 0; i < 10000; ++i)
        cursor.Move("code", i % 700, i % 600, large);
      {
        std::lock_guard<std::mutex> guard(screen.lock);
        screen.stalled = false;
        screen.changed.notify_all();
      }
      auto next = screen.Wait(2);
      assert(next.visible && next.x == 9999 % 700 - 1 && next.y == 9999 % 600 - 1);
      cursor.Move("code", next.x + 1, next.y + 1, large);
      cursor.Hide();
      assert(!screen.Wait(3).visible);
      cursor.Move("code", next.x + 1, next.y + 1, large);
      assert(screen.Wait(4).visible);
    }
    assert(screen.destroyed && screen.frames.size() == 4);
  }
}
