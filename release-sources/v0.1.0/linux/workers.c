// SPDX-FileCopyrightText: 2026 Muhammad H. Ali
// SPDX-License-Identifier: MIT
// Linux process lifecycle adapter. Each child is the user's independent
// Clyth application and owns its H2O sessions, listener, and allocator state.
#define _GNU_SOURCE
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void signal_workers(const pid_t *children, unsigned count, int signo) {
    for (unsigned i = 0; i < count; i++)
        if (children[i] > 0) kill(children[i], signo);
}

static long long monotonic_ms(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) return -1;
    return ts.tv_sec * 1000LL + ts.tv_nsec / 1000000;
}

int main(int argc, char **argv) {
    char *end;
    if (argc < 3) {
        fputs("usage: http-workers COUNT PROGRAM [ARG ...]\n", stderr);
        return 2;
    }
    long n = strtol(argv[1], &end, 10);
    if (*end || end == argv[1] || n < 1 || n > 256) return 2;
    sigset_t watched, previous;
    sigemptyset(&watched);
    sigaddset(&watched, SIGCHLD);
    sigaddset(&watched, SIGINT);
    sigaddset(&watched, SIGTERM);
    sigaddset(&watched, SIGHUP);
    if (sigprocmask(SIG_BLOCK, &watched, &previous)) return 1;
    const int signals[] = {SIGCHLD, SIGINT, SIGTERM, SIGHUP};
    for (unsigned i = 0; i < sizeof signals/sizeof signals[0]; i++)
        if (signal(signals[i], SIG_DFL) == SIG_ERR) return 1;
    pid_t children[256] = {0}, parent = getpid();
    unsigned started = 0;
    char **arguments = calloc((size_t)argc, sizeof *arguments);
    if (!arguments) return 1;
    memcpy(arguments, argv + 2, (size_t)(argc - 2) * sizeof *arguments);
    int status = 0, stopping = 0;
    for (; started < (unsigned)n; started++) {
        pid_t child = fork();
        if (child < 0) { perror("starting HTTP worker"); status = 1; break; }
        if (child == 0) {
            if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent) _exit(125);
            if (sigprocmask(SIG_SETMASK, &previous, NULL)) _exit(125);
            char ordinal[16];
            snprintf(ordinal, sizeof ordinal, "%u", started);
            arguments[argc - 2] = ordinal;
            execvp(arguments[0], arguments);
            perror("executing HTTP worker");
            _exit(126);
        }
        children[started] = child;
    }
    free(arguments);
    unsigned alive = started;
    long long deadline = 0;
    while (alive) {
        if (status && !stopping) {
            signal_workers(children, started, SIGTERM);
            deadline = monotonic_ms() + 3000;
            stopping = 1;
        }
        struct timespec timeout = {.tv_nsec = 100000000};
        int signo = sigtimedwait(&watched, NULL, stopping ? &timeout : NULL);
        if (signo == SIGHUP || signo == SIGINT || signo == SIGTERM) {
            if (!stopping) {
                stopping = 1;
                signal_workers(children, started, SIGTERM);
                deadline = monotonic_ms() + 3000;
            }
        } else if (signo < 0 && errno != EINTR && errno != EAGAIN) { status = 1; }
        if (stopping && monotonic_ms() >= deadline) {
            signal_workers(children, started, SIGKILL);
            status = 1;
        }
        for (unsigned i = 0; i < started; i++) {
            if (!children[i]) continue;
            int st;
            pid_t done = waitpid(children[i], &st, WNOHANG);
            if (done < 0 && errno == EINTR) continue;
            if (done == 0) continue;
            if (done < 0 || !WIFEXITED(st) || WEXITSTATUS(st) != 0 || !stopping) status = 1;
            children[i] = 0;
            alive--;
        }
    }
    return status;
}
