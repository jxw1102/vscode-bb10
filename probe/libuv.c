#include <stdio.h>
#include <uv.h>

static void on_timer(uv_timer_t* timer) {
    uv_close((uv_handle_t*)timer, NULL);
}

int main(void) {
    uv_loop_t loop;
    uv_timer_t timer;
    int status = uv_loop_init(&loop);
    if (status == 0) {
        status = uv_timer_init(&loop, &timer);
        if (status == 0) {
            status = uv_timer_start(&timer, on_timer, 1, 0);
            if (status != 0) {
                uv_close((uv_handle_t*)&timer, NULL);
            }
            uv_run(&loop, UV_RUN_DEFAULT);
        }
        int close_status = uv_loop_close(&loop);
        if (status == 0) {
            status = close_status;
        }
    }
    if (status != 0) {
        fprintf(stderr, "libuv timer failed: %s\n", uv_strerror(status));
        return 1;
    }
    printf("BB10_LIBUV_TIMER_OK %s\n", uv_version_string());
    return 0;
}
