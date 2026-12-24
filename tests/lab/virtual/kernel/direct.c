/*
 * Disposable PackSphere QEMU lab ONLY. The first sector of the labelled
 * synthetic 8 MiB disk is reserved for this writer. No filesystem is expected.
 * Build with: cc -std=c11 -O2 -Wall -Wextra -Werror -static -s -o root/direct direct.c
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>

#define DISK "/dev/vda"
#define SYS "/sys/block/vda/"
#define DISK_BYTES (UINT64_C(16384) * 512)

/* Accept one complete text value only, with an optional trailing newline. */
static int get_text(const char *path, char *out, size_t cap) {
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return -1;
    ssize_t n = read(fd, out, cap);
    int err = errno;
    close(fd);
    if (n < 0) {
        errno = err;
        return -1;
    }
    if (!n || (size_t)n == cap || memchr(out, '\0', (size_t)n)) {
        errno = EINVAL;
        return -1;
    }
    if (out[n-1] == '\n') --n;
    out[n] = '\0';
    return 0;
}

static int node_matches(char id) {
    char cmd[4096], expect[] = "psnode=A";
    expect[7] = id;
    if (get_text("/proc/cmdline", cmd, sizeof(cmd)) < 0) return 0;
    int seen = 0;
    char *save = NULL;
    for (char *p = strtok_r(cmd, " \t\r\n", &save); p;
         p = strtok_r(NULL, " \t\r\n", &save)) {
        if (strncmp(p, "psnode=", 7)) continue;
        if (strcmp(p, expect) || seen) return 0;
        seen = 1;
    }
    return seen;
}

/* Return 0 for an absent hotplug device, -1 for any identity mismatch. */
static int target_ready(dev_t *dev) {
    char serial[128], size[64], number[64], suffix;
    struct stat st;
    unsigned ma, mi;
    if (get_text(SYS "serial", serial, sizeof(serial)) ||
        get_text(SYS "size", size, sizeof(size)) ||
        get_text(SYS "dev", number, sizeof(number)) || lstat(DISK, &st))
        return errno == ENOENT ? 0 : -1;
    if (strcmp(serial, "PS-LAB-V1") || strcmp(size, "16384") ||
        sscanf(number, "%u:%u%c", &ma, &mi, &suffix) != 2 ||
        !S_ISBLK(st.st_mode) || st.st_rdev != makedev(ma, mi))
        return -1;
    *dev = st.st_rdev;
    return 1;
}

static void tick(void) {
    struct timespec delay = { .tv_sec = 0, .tv_nsec = 200000000 };
    while (nanosleep(&delay, &delay) < 0 && errno == EINTR) {}
}

int main(int argc, char **argv) {
    if (argc != 2 || (strcmp(argv[1], "A") && strcmp(argv[1], "B")) ||
        !node_matches(argv[1][0])) {
        fputs("direct: missing or mismatched guest identity\n", stderr);
        return 2;
    }
    char node = argv[1][0];
    dev_t dev, after;
    int ready;
    unsigned remaining = 6000; /* Allow 20 guest minutes for TCG boot and replication. */
    while ((ready = target_ready(&dev)) == 0 && remaining) {
        --remaining;
        tick();
    }
    if (ready != 1) {
        fprintf(stderr, "direct %c: %s\n", node, ready == 0 ? "hotplug timed out" : "wrong lab disk");
        return 3;
    }
    int fd = open(DISK, O_WRONLY | O_CLOEXEC | O_NOFOLLOW | O_DSYNC);
    if (fd < 0) {
        perror("direct: open synthetic lab disk");
        return 4;
    }
    struct stat st;
    uint64_t bytes;
    if (fstat(fd, &st) || !S_ISBLK(st.st_mode) || st.st_rdev != dev ||
        ioctl(fd, BLKGETSIZE64, &bytes) || bytes != DISK_BYTES ||
        target_ready(&after) != 1 || after != dev) {
        fputs("direct: device changed during open\n", stderr);
        close(fd);
        return 5;
    }
    /* Intentionally keep this descriptor open, ignoring all application locks. */
    for (unsigned long long sequence = 1; ; ++sequence) {
        char sector[512] = {0};
        snprintf(sector, sizeof(sector), "%c %llu\n", node, sequence);
        ssize_t n;
        do {
            n = pwrite(fd, sector, sizeof(sector), 0);
        } while (n < 0 && errno == EINTR);
        if (n != (ssize_t)sizeof(sector)) {
            if (n < 0) perror("direct: pwrite");
            else fputs("direct: short write\n", stderr);
            close(fd);
            return 6;
        }
        if (sequence == 1) fprintf(stderr, "direct %c: first sector committed\n", node);
        tick();
    }
}
