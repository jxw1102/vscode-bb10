// Host-only Screen substitute for check-cursor-layer.cc.
#pragma once
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <vector>

using screen_context_t = void*;
using screen_window_t = void*;
using screen_buffer_t = void*;
enum {
  SCREEN_APPLICATION_CONTEXT, SCREEN_CHILD_WINDOW, SCREEN_PROPERTY_ID_STRING,
  SCREEN_PROPERTY_VISIBLE, SCREEN_PROPERTY_SENSITIVITY, SCREEN_SENSITIVITY_NEVER,
  SCREEN_PROPERTY_FORMAT, SCREEN_FORMAT_RGBA8888, SCREEN_PROPERTY_USAGE,
  SCREEN_USAGE_READ, SCREEN_USAGE_WRITE, SCREEN_PROPERTY_TRANSPARENCY,
  SCREEN_TRANSPARENCY_SOURCE_OVER, SCREEN_PROPERTY_ZORDER, SCREEN_PROPERTY_BUFFER_SIZE,
  SCREEN_PROPERTY_SIZE, SCREEN_PROPERTY_SOURCE_SIZE, SCREEN_PROPERTY_ALPHA_MODE, SCREEN_NON_PRE_MULTIPLIED_ALPHA,
  SCREEN_PROPERTY_RENDER_BUFFERS, SCREEN_PROPERTY_POINTER, SCREEN_PROPERTY_STRIDE,
  SCREEN_PROPERTY_POSITION
};
struct Frame { int x, y, visible, width, height, source_width, source_height; };
struct Display {
  std::mutex lock;
  std::condition_variable changed;
  std::vector<Frame> frames;
  bool stalled = true;
  Frame current{};
  std::thread::id worker;
  unsigned char pixels[44][144]{};
  bool destroyed = false;

  Frame Wait(size_t count) {
    std::unique_lock<std::mutex> guard(lock);
    if (!changed.wait_for(guard, std::chrono::seconds(3),
                          [&] { return frames.size() >= count; }))
      std::abort();
    assert(frames.size() == count);
    return frames.back();
  }
};
inline Display* display;
inline int screen_create_context(void** ctx, int) {
  *ctx = display;
  display->worker = std::this_thread::get_id();
  return 0;
}
inline int screen_create_window_type(void** win, void* ctx, int type) {
  assert(type == SCREEN_CHILD_WINDOW);
  *win = ctx;
  return 0;
}
inline int screen_join_window_group(void*, const char*) { return 0; }
inline int screen_set_window_property_cv(void*, int, int, const char*) { return 0; }
inline int screen_set_window_property_iv(void*, int key, const int* v) {
  assert(std::this_thread::get_id() == display->worker);
  auto& f = display->current;
  switch (key) {
    case SCREEN_PROPERTY_VISIBLE: f.visible = *v; break;
    case SCREEN_PROPERTY_POSITION: f.x = v[0]; f.y = v[1]; break;
    case SCREEN_PROPERTY_SIZE: f.width = f.source_width = v[0]; f.height = f.source_height = v[1]; break;
    case SCREEN_PROPERTY_SOURCE_SIZE: f.source_width = v[0]; f.source_height = v[1]; break;
    case SCREEN_PROPERTY_SENSITIVITY: assert(*v == SCREEN_SENSITIVITY_NEVER); break;
  }
  return 0;
}
inline int screen_create_window_buffers(void*, int n) { assert(n == 1); return 0; }
inline int screen_get_window_property_pv(void*, int, void** buf) { *buf = display; return 0; }
inline int screen_get_buffer_property_pv(void*, int, void** mem) {
  *mem = display->pixels;
  return 0;
}
inline int screen_get_buffer_property_iv(void*, int, int* stride) {
  *stride = sizeof(display->pixels[0]);
  return 0;
}
inline int screen_post_window(void*, void*, int, int*, int) {
  std::unique_lock<std::mutex> guard(display->lock);
  display->frames.push_back(display->current);
  display->changed.notify_all();
  if (!display->changed.wait_for(guard, std::chrono::seconds(3),
                                 [] { return !display->stalled; }))
    std::abort();
  return 0;
}
inline int screen_destroy_window(void*) { display->destroyed = true; return 0; }
inline int screen_destroy_context(void*) { assert(display->destroyed); return 0; }
