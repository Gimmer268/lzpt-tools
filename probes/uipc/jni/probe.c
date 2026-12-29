#include <jni.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

typedef int (*valloc_fn)(int type, void **msg, int size, int flag);
typedef int (*send_fn)(int type, void *msg);
typedef int (*send_sync_fn)(int type, void *msg);
typedef int (*rcv_fn)(int type, void **msg, int timeout_ms);
typedef int (*free_msg_fn)(int type, void *msg);
typedef int (*msg_size_fn)(void *msg);
typedef int (*stat_fn)(int type, uint32_t out[4]);
static void *g_handle;
static valloc_fn g_valloc;
static send_fn g_send;
static send_sync_fn g_send_sync;
static rcv_fn g_rcv;
static free_msg_fn g_free_msg;
static msg_size_fn g_msg_size;
static stat_fn g_stat;
static char g_error[256];
static uint8_t g_reply[0x800];
static int g_reply_size;

static void set_error(const char *text)
{
    snprintf(g_error, sizeof(g_error), "%s", text);
}

static int load_symbols(void)
{
    if (g_handle)
        return 0;
    g_handle = dlopen("/system/lib/libosal_uipc.so", RTLD_NOW | RTLD_LOCAL);
    if (!g_handle) {
        snprintf(g_error, sizeof(g_error), "dlopen: %s", dlerror());
        return -1;
    }
    g_valloc = (valloc_fn)dlsym(g_handle, "osal_valloc_msg_wait");
    g_send = (send_fn)dlsym(g_handle, "osal_snd_msg");
    g_send_sync = (send_sync_fn)dlsym(g_handle, "osal_snd_sync_msg");
    g_rcv = (rcv_fn)dlsym(g_handle, "osal_rcv_msg_tmo");
    g_free_msg = (free_msg_fn)dlsym(g_handle, "osal_free_msg");
    g_msg_size = (msg_size_fn)dlsym(g_handle, "osal_msg_size");
    g_stat = (stat_fn)dlsym(g_handle, "osal_stat_msgq");
    if (!g_valloc || !g_send || !g_send_sync || !g_rcv || !g_free_msg ||
        !g_msg_size || !g_stat) {
        set_error("required libosal_uipc symbols are missing");
        return -2;
    }
    return 0;
}

static void put_u16(uint8_t *p, uint16_t value)
{
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
}

static void put_u32(uint8_t *p, uint32_t value)
{
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
    p[2] = (uint8_t)(value >> 16);
    p[3] = (uint8_t)(value >> 24);
}

JNIEXPORT jstring JNICALL
Java_com_gimmer268_a7r2uipc_ProbeActivity_nativeSelfTest(JNIEnv *env, jobject self)
{
    (void)self;
    char text[512];
    if (load_symbols() != 0)
        return (*env)->NewStringUTF(env, g_error);

    int fd = open("/dev/uipc", O_RDWR);
    int saved_errno = errno;
    if (fd >= 0)
        close(fd);
    snprintf(text, sizeof(text),
             "libosal_uipc.so=loaded\n"
             "valloc=%p send=%p sync=%p recv=%p free=%p size=%p stat=%p\n"
             "/dev/uipc=%s errno=%d",
             g_valloc, g_send, g_send_sync, g_rcv, g_free_msg, g_msg_size, g_stat,
             fd >= 0 ? "open-ok" : "open-failed", fd >= 0 ? 0 : saved_errno);
    return (*env)->NewStringUTF(env, text);
}

JNIEXPORT jstring JNICALL
Java_com_gimmer268_a7r2uipc_ProbeActivity_nativeQueue(
    JNIEnv *env, jobject self, jint block, jint code, jint queue)
{
    (void)self;
    if (load_symbols() != 0)
        return NULL;

    void *message = NULL;
    int rc = g_valloc((int)queue, &message, 0x140, 1);
    if (rc < 0 || !message) {
        snprintf(g_error, sizeof(g_error), "valloc rc=%d errno=%d msg=%p", rc, errno, message);
        return NULL;
    }

    memset(message, 0, 0x140);
    uint8_t *p = (uint8_t *)message;
    p[0] = 1;
    p[1] = 1;
    put_u16(p + 2, 1);
    put_u32(p + 4, 4);
    put_u16(p + 8, 0x40);
    put_u16(p + 0x18, (uint16_t)block);
    put_u16(p + 0x1a, (uint16_t)code);
    /* testcmd_sndmsg writes its timeout argument at message[-4]. */
    *((uint32_t *)message - 1) = 5000u;

    /*
     * Sony's libtestcmd uses osal_snd_sync_msg for this request.  Its
     * response is written back into the same message buffer.  The old
     * probe guessed a reply queue (0x00dc0000) and used async
     * osal_snd_msg, so it could never receive the response.
     */
    rc = g_send_sync((int)queue, message);
    if (rc != 0) {
        snprintf(g_error, sizeof(g_error), "send_sync rc=%d errno=%d", rc, errno);
        g_free_msg((int)queue, message);
        return NULL;
    }

    int size = g_msg_size(message);
    if (size <= 0 || size > (int)sizeof(g_reply))
        size = 0x140;
    memcpy(g_reply, message, (size_t)size);
    g_reply_size = size;
    g_free_msg((int)queue, message);

    snprintf(g_error, sizeof(g_error), "sync reply queue=0x%08x bytes=%d",
             (unsigned)queue, g_reply_size);
    return (*env)->NewStringUTF(env, g_error);
}

JNIEXPORT jbyteArray JNICALL
Java_com_gimmer268_a7r2uipc_ProbeActivity_nativeDrainReply(JNIEnv *env, jobject self)
{
    (void)self;
    if (load_symbols() != 0)
        return NULL;

    if (g_reply_size <= 0) {
        set_error("no synchronized reply has been captured");
        return NULL;
    }

    jbyteArray result = (*env)->NewByteArray(env, g_reply_size);
    if (!result) {
        set_error("NewByteArray failed");
        return NULL;
    }
    (*env)->SetByteArrayRegion(env, result, 0, g_reply_size, (const jbyte *)g_reply);
    return result;
}

JNIEXPORT jstring JNICALL
Java_com_gimmer268_a7r2uipc_ProbeActivity_nativeLastError(JNIEnv *env, jobject self)
{
    (void)self;
    return (*env)->NewStringUTF(env, g_error[0] ? g_error : "unknown UIPC error");
}
