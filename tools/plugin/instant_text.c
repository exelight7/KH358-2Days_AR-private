/* Draws a talk box's whole line at once: the game types one glyph a frame from the left,
 * which shows an Arabic line backwards. Build: tools/plugin/build.bat */
#include <kh/kh_engine.h>

static const KhHost *host;
static int (*previous)(void);
static int told;

static int whole_line(void)
{
    int i = 0;
    while (i < 1000 && previous()) /* 0 at the end of the text */
        i++;
    if (!told && i) {
        told = 1;
        host->log(host->plugin, KH_LOG_INFO, "talk line drawn at once");
    }
    return 0;
}

static KhResult start(const KhHost *given)
{
    const KhEngine *engine;
    host = given;
    engine = (const KhEngine *)host->find(host->plugin, KH_ENGINE, KH_ENGINE_VERSION);
    if (!engine || engine->replace("Ov002_StepCrawlChar", (void *)whole_line, (void **)&previous) != KH_OK)
        return KH_UNSUPPORTED;
    host->log(host->plugin, KH_LOG_INFO, "started");
    return KH_OK;
}

static void stop(void) {}

static const KhPluginDescriptor descriptor = KH_PLUGIN_DESCRIPTOR("Arabic instant text", start, stop);

KH_PLUGIN_EXPORT const KhPluginDescriptor *kh_plugin_query(void) { return &descriptor; }
