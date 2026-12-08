// Beta 2: drives the touch pad as a finger would and checks the cords (pin parameters), the scrolling and the drawn pucks.
//   patch_test <plugin.so> <empty scratch folder>      (built against the staged beta2 sources)
#include <dlfcn.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "mpc_vst2_abi.h"
#include "params_gen.h"
#include "patch_layout_gen.h"

using namespace w208;

static int fails = 0, told = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL: " __VA_ARGS__); std::printf("\n"); } } while (0)
static VstIntPtr host(AEffect *, VstInt32 op, VstInt32, VstIntPtr, void *, float)
{
	if (op == audioMasterAutomate)
		++told;
	return op == audioMasterVersion ? 2400 : 0;
}
static void wait(int ms) { usleep(useconds_t(ms) * 1000); }
static AEffect *e;

static int view() { return int(std::lround(e->getParameter(e, kP_view) * 2)); }
static int pin(int param) { return int(std::lround(e->getParameter(e, param) * 5)); }

static void touch(float sx, float sy) // screen pixels
{
	e->setParameter(e, kP_tcx, sx / float(lay::kPageW));
	e->setParameter(e, kP_tcy, 1.0f - (sy - float(lay::kHead)) / float(lay::kPageH - lay::kHead));
	wait(25);
}
static void lift_finger()
{
	e->setParameter(e, kP_tcx, 0.0f);
	e->setParameter(e, kP_tcy, 0.0f);
	wait(200);
}
static void drag(float x0, float y0, float x1, float y1)
{
	touch(x0, y0);
	for (int i = 1; i <= 10; ++i)
		touch(x0 + (x1 - x0) * float(i) / 10, y0 + (y1 - y0) * float(i) / 10);
	lift_finger();
}
static int shownChunks()
{
	int n = 0;
	for (int i = 0; i < lay::kColours * lay::kChunks; ++i)
		n += e->getParameter(e, kP_pv0_0 + i) > 0.5f;
	return n;
}

int main(int argc, char **argv)
{
	if (argc < 3)
		return 2;
	const std::string folder = std::string(argv[2]) + "/VST2 Plugins";
	mkdir(folder.c_str(), 0755);
	mkdir((folder + "/b2").c_str(), 0755);
	setenv("MPC_PLUGIN_FOLDER", (folder + "/b2").c_str(), 1);
	void *lib = dlopen(argv[1], RTLD_NOW);
	CHECK(lib, "dlopen: %s", dlerror());
	if (!lib)
		return 1;
	e = reinterpret_cast<AEffect *(*)(audioMasterCallback)>(dlsym(lib, "VSTPluginMain"))(host);
	e->dispatcher(e, effOpen, 0, 0, nullptr, 0);
	wait(1000);
	CHECK(pin(kP_pin_levela_env) > 0, "Init has no cord from the envelope to gate A");

	// view 2 (pulser and oscillators): env at (1200, 531), timbre's jack at (2028, 566) is on view 3; pitch at (1788, 566)
	e->setParameter(e, kP_view, 0.5f);
	wait(400);
	const float ox = float(lay::kViewX[1]);
	drag(1200 - ox, 531, 1788 - ox, 566);
	CHECK(pin(kP_pin_pitch_env) == 1, "drag env -> pitch: pin %d", pin(kP_pin_pitch_env));
	wait(600);
	// playing: numbered plugs, no cords over the controls; patch mode: cords too
	auto tags = [&]() {
		int n = 0;
		for (int i = 0; i < lay::kTags * 2; ++i)
			n += e->getParameter(e, kP_tv00a + i * 3) > 0.05f;
		return n;
	};
	CHECK(tags() >= 2, "no plugs shown: %d", tags());
	// every plug's centre lands on a jack (the MPC keeps the picture inside its pad), but for plugs fanned in a shared jack
	{
		int off = 0;
		for (int i = 0; i < lay::kTags * 2; ++i) {
			if (e->getParameter(e, kP_tv00a + i * 3) <= 0.05f)
				continue;
			const float x = e->getParameter(e, kP_tg00ax + i * 3) * float(lay::kPageW - lay::kTagD) + 0.5f * lay::kTagD;
			const float y = (1.0f - e->getParameter(e, kP_tg00ax + i * 3 + 1)) * float(lay::kPageH - lay::kTagD) + 0.5f * lay::kTagD;
			bool near = false;
			for (int j = 0; j < lay::kNumJacks; ++j)
				for (int k = 0; k < 3; ++k)
					near = near || (std::fabs(x - (float(lay::kJacks[j].x) - ox + 10.0f * k)) < 1.0f &&
					                std::fabs(y - (float(lay::kJacks[j].y) - 10.0f * k)) < 1.0f);
			off += !near;
		}
		CHECK(off == 0, "%d plugs are not on a jack", off);
	}
	{ // PANEL's Q-Links act on the section whose title was tapped, and take its values
		CHECK(e->getParameter(e, kP_qcv) < 0.5f && e->getParameter(e, kP_qv00) < 0.5f, "Q-Link marks before any title was tapped");
		e->setParameter(e, kP_qfocus, 1.0f / 7.0f);
		wait(200);
		e->setParameter(e, kP_q01, 0.7f);
		wait(100);
		CHECK(std::fabs(e->getParameter(e, kP_seq_v1) - 0.7f) < 0.02f, "Q-Link 1 on the sequencer: step 1 is %f", e->getParameter(e, kP_seq_v1));
		const float reverb = e->getParameter(e, kP_reverb);
		e->setParameter(e, kP_qfocus, 1.0f);
		wait(200);
		CHECK(std::fabs(e->getParameter(e, kP_q01 + 2) - reverb) < 0.02f, "Q-Link 3 on the output section does not show reverb");
		CHECK(std::fabs(e->getParameter(e, kP_seq_v1) - 0.7f) < 0.02f, "changing section moved step 1");
		e->setParameter(e, kP_qfocus, 1.0f / 7.0f);
		wait(200);
		CHECK(e->getParameter(e, kP_qcv) > 0.5f || e->getParameter(e, kP_view) > 0.1f, "no corners round the section on screen");
	}
	// while a cord is in hand: the jacks that can take it are ringed and the sides that scroll are lit
	auto hint = [&](int p) { return e->getParameter(e, p); };
	touch(1690 - ox, 531);
	touch(1690 - ox, 480);
	touch(1600 - ox, 420);
	wait(300);
	auto rings = [&]() { int n = 0; for (int i = 0; i < 14; ++i) n += hint(kP_rv00 + i) > 0.05f; return n; };
	CHECK(rings() > 0, "from an output: no rings");
	CHECK(hint(kP_edge_l) > 0.5f && hint(kP_edge_r) > 0.5f, "no edge strips");
	CHECK(hint(kP_hover) < 0.5f, "hover ring over bare panel");
	touch(1518 - ox, 500);
	touch(1518 - ox, 566);
	wait(300);
	CHECK(hint(kP_hover) > 0.5f, "no hover ring over a jack");
	touch(1518 - ox, 450);
	touch(600, 200);
	lift_finger();
	CHECK(rings() == 0 && hint(kP_edge_l) < 0.5f && hint(kP_edge_r) < 0.5f, "hints left on after letting go");
	CHECK(shownChunks() == 0, "cords drawn outside patch mode");
	e->setParameter(e, kP_cables, 1.0f);
	wait(600);
	CHECK(shownChunks() > 0, "no cords in patch mode");
	CHECK(e->getParameter(e, kP_pview) > 0.5f, "cords are not on top in patch mode");
	touch(640, 200);
	lift_finger();
	CHECK(e->getParameter(e, kP_cables) < 0.5f, "a tap on bare panel did not leave patch mode");
	// the second env jack (1930, 531) gives value 2; tap it, then tap the destination
	touch(1930 - ox, 531);
	lift_finger();
	touch(1518 - ox, 566);
	lift_finger();
	CHECK(pin(kP_pin_freq_env) == 2, "tap, tap env -> mod freq: pin %d", pin(kP_pin_freq_env));
	CHECK(pin(kP_pin_levela_env) > 0, "a second cord from the envelope pulled the first");
	// dragging a plug off a destination onto nothing pulls the cord
	drag(1518 - ox, 566, 600, 200);
	CHECK(pin(kP_pin_freq_env) == 0, "pulling a cord left pin %d", pin(kP_pin_freq_env));
	// output to output is refused
	drag(1440 - ox, 531, 1690 - ox, 531);
	CHECK(pin(kP_pin_freq_seq) == 0 && pin(kP_pin_period_pulser) == 0, "an output joined an output");
	// a swipe on bare panel scrolls
	drag(900, 200, 300, 205);
	CHECK(view() == 2, "swipe left: view %d", view());
	drag(300, 200, 900, 205);
	CHECK(view() == 1, "swipe right: view %d", view());
	// a plug held at the right side scrolls, and can be dropped there: pulser (1440) to level A (2348, view 3)
	for (float x = 1440 - ox, y = 531; x < 1100; x += 150, y -= 35)
		touch(x, y);
	touch(1100, 400);
	for (int i = 0; i < 45 && view() != 2; ++i)
		touch(1265, 400);
	CHECK(view() == 2, "edge scroll: view %d", view());
	const float ox2 = float(lay::kViewX[2]);
	for (float x = 1265; x > 2348 - ox2; x -= 150)
		touch(x, 440);
	touch(2348 - ox2, 500);
	touch(2348 - ox2, 566);
	lift_finger();
	CHECK(pin(kP_pin_levela_pulser) == 1, "edge scroll then drop: pin %d", pin(kP_pin_levela_pulser));
	// pull all
	e->setParameter(e, kP_unpatch, 1.0f);
	wait(500);
	CHECK(pin(kP_pin_levela_pulser) == 0 && pin(kP_pin_pitch_env) == 0 && pin(kP_pin_levela_env) == 0, "pull all left cords");
	wait(300);
	CHECK(shownChunks() == 0, "pucks left after pulling all: %d", shownChunks());
	// PATCHING: drag only ignores taps, tap only ignores drags
	e->setParameter(e, kP_view, 0.5f);
	wait(200);
	e->setParameter(e, kP_patching, 0.5f); // drag
	touch(1930 - ox, 531);
	lift_finger();
	touch(1518 - ox, 566);
	lift_finger();
	CHECK(pin(kP_pin_freq_env) == 0, "tap patched although set to drag");
	e->setParameter(e, kP_patching, 1.0f); // tap
	drag(1930 - ox, 540, 1518 - ox, 566);
	CHECK(pin(kP_pin_freq_env) == 0, "drag patched although set to tap");
	e->setParameter(e, kP_patching, 0.0f);
	// the arrows
	e->setParameter(e, kP_view_next, 1.0f);
	wait(100);
	e->setParameter(e, kP_view_next, 0.0f);
	CHECK(view() == 2, "arrow right: view %d", view());
	e->setParameter(e, kP_view_prev, 1.0f);
	wait(100);
	e->setParameter(e, kP_view_prev, 0.0f);
	CHECK(view() == 1, "arrow left: view %d", view());

	// the preset list: save, find it, rename it, load a factory one and it, delete it
	auto press = [&](int p) {
		e->setParameter(e, p, 1.0f);
		wait(60);
		e->setParameter(e, p, 0.0f);
		wait(400);
	};
	auto text = [&](int p) {
		char b[256] = {0};
		e->dispatcher(e, effGetParamDisplay, p, 0, b, 0);
		return std::string(b);
	};
	const std::string user = std::string(argv[2]) + "/MPC Documents/Plugin Presets/Instruments/b2/";
	struct stat st;
	auto exists = [&](const char *n) { return stat((user + n).c_str(), &st) == 0; };
	wait(900);
	e->setParameter(e, kP_tim, 0.61f);
	press(kP_pr_save);
	for (int i = 0; i < 20; ++i)
		press(kP_kb_bksp);
	press(kP_kb_a);
	press(kP_kb_save);
	wait(700);
	CHECK(exists("A.xpl"), "SAVE on SETTINGS wrote no file");
	std::printf("list: \"%s\" / \"%s\"\n", text(kP_pr_info).c_str(), text(kP_pr_row0).c_str());
	CHECK(text(kP_pr_row0) == "A", "the list's first row is \"%s\"", text(kP_pr_row0).c_str());
	e->setParameter(e, kP_pr_sel, 1.0f / 8);
	press(kP_pr_ren);
	press(kP_kb_b);
	press(kP_kb_save);
	wait(700);
	CHECK(exists("Ab.xpl") && !exists("A.xpl"), "RENAME");
	CHECK(text(kP_pr_row0) == "Ab", "renamed row is \"%s\"", text(kP_pr_row0).c_str());
	e->setParameter(e, kP_pr_bank, 1.0f);
	wait(300);
	e->setParameter(e, kP_pr_sel, 2.0f / 8);
	press(kP_pr_load);
	CHECK(std::fabs(e->getParameter(e, kP_tim) - 0.61f) > 0.02f, "loading a factory program changed nothing");
	e->setParameter(e, kP_pr_bank, 0.0f);
	wait(300);
	e->setParameter(e, kP_pr_sel, 1.0f / 8);
	press(kP_pr_load);
	CHECK(std::fabs(e->getParameter(e, kP_tim) - 0.61f) < 0.01f, "the saved preset did not load: %f", e->getParameter(e, kP_tim));
	e->setParameter(e, kP_pr_sel, 1.0f / 8);
	press(kP_pr_del);
	wait(500);
	CHECK(!exists("Ab.xpl"), "DELETE left the file");

	// a factory program's cords are drawn, and an idle plugin goes quiet
	int fig = -1;
	for (int i = 0; i < e->numPrograms; ++i) {
		char b[256] = {0};
		e->dispatcher(e, effGetProgramNameIndexed, i, 0, b, 0);
		if (std::string(b).find("FIG21") != std::string::npos)
			fig = i;
	}
	e->setParameter(e, kP_cables, 1.0f);
	wait(600);
	told = 0;
	e->dispatcher(e, effSetProgram, 0, fig, nullptr, 0);
	wait(2000);
	std::printf("FIG21: %d chunks of cord, %d values told to the host\n", shownChunks(), told);
	CHECK(shownChunks() > 0, "FIG21 draws no cords");
	CHECK(told < 4000, "a program load told the host %d values", told);
	told = 0;
	wait(1000);
	CHECK(told < 100, "idle, yet %d values told in a second", told);
	e->dispatcher(e, effClose, 0, 0, nullptr, 0);
	std::printf("patching: %d failure(s)\n", fails);
	return fails ? 1 : 0;
}
