// Drives the built plugin as the MPC would: SAVE, type on the drawn keyboard, check the preset file and the PRESET menu,
// pick programs, DELETE.   preset_test <plugin.so> <empty scratch folder>
#include <dlfcn.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "mpc_vst2_abi.h"
#include "../src/m208/presets_factory.h"
#include "../src/params_gen.h"

using namespace w208;

static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL: " __VA_ARGS__); std::printf("\n"); } } while (0)

static VstIntPtr host(AEffect *, VstInt32 op, VstInt32, VstIntPtr, void *, float) { return op == audioMasterVersion ? 2400 : 0; }

static void wait(int ms) { usleep(useconds_t(ms) * 1000); }

int main(int argc, char **argv)
{
	if (argc < 3)
		return 2;
	const std::string drive = argv[2], folder = drive + "/VST2 Plugins/sd88me - VST - Weasel-208";
	const std::string user = drive + "/MPC Documents/Plugin Presets/Instruments/sd88me - VST - Weasel-208";
	mkdir((drive + "/VST2 Plugins").c_str(), 0755);
	mkdir(folder.c_str(), 0755);
	setenv("MPC_PLUGIN_FOLDER", folder.c_str(), 1);
	void *lib = dlopen(argv[1], RTLD_NOW);
	CHECK(lib, "dlopen: %s", dlerror());
	if (!lib)
		return 1;
	auto entry = reinterpret_cast<AEffect *(*)(audioMasterCallback)>(dlsym(lib, "VSTPluginMain"));
	AEffect *e = entry(host);
	e->dispatcher(e, effOpen, 0, 0, nullptr, 0);
	auto program = [&](int n) {
		char b[256] = {0};
		e->dispatcher(e, effGetProgramNameIndexed, n, 0, b, 0);
		return std::string(b);
	};
	auto tap = [&](int p) {
		e->setParameter(e, p, 1.0f);
		wait(40);
		e->setParameter(e, p, 0.0f);
		wait(300);
	};
	const int firstUser = 1 + kNumFactoryPresets; // Init, the factory programs, then the user slots
	const std::string empty = program(firstUser);
	std::printf("%d programs; empty user slot reads \"%s\"\n", int(e->numPrograms), empty.c_str());
	CHECK(program(0) == "Init", "program 0 is %s", program(0).c_str());

	e->setParameter(e, kP_tim, 0.73f);
	e->setParameter(e, kP_pin_timbre_seq, 1.0f);
	tap(kP_fav_add);
	CHECK(e->getParameter(e, kP_kb_open) > 0.0f, "SAVE did not open the keyboard");
	for (int i = 0; i < 24; ++i)
		tap(kP_kb_bksp);
	tap(kP_kb_a);
	tap(kP_kb_b);
	tap(kP_kb_save);
	wait(500);
	CHECK(e->getParameter(e, kP_kb_open) == 0.0f, "the keyboard stayed open");
	const std::string file = user + "/Ab.xpl";
	struct stat st;
	const bool saved = stat(file.c_str(), &st) == 0 || stat((user + "/AB.xpl").c_str(), &st) == 0;
	CHECK(saved, "no preset file in %s", user.c_str());
	const std::string slot = program(firstUser);
	std::printf("user slot 1: \"%s\"\n", slot.c_str());
	CHECK(slot != empty && slot.find("Ab") != std::string::npos, "the saved preset is not in the PRESET menu");

	// pick Init, then the saved one: its sound comes back
	e->dispatcher(e, effSetProgram, 0, 1, nullptr, 0);
	wait(100);
	CHECK(std::fabs(e->getParameter(e, kP_tim)) < 0.01f && e->getParameter(e, kP_pin_timbre_seq) < 0.5f, "Init did not reset");
	e->dispatcher(e, effSetProgram, 0, firstUser, nullptr, 0);
	wait(100);
	CHECK(std::fabs(e->getParameter(e, kP_tim) - 0.73f) < 0.01f && e->getParameter(e, kP_pin_timbre_seq) >= 0.5f,
	      "the saved preset did not come back (%f)", e->getParameter(e, kP_tim));

	tap(kP_fav_del);
	wait(500);
	CHECK(stat(file.c_str(), &st) != 0 && stat((user + "/AB.xpl").c_str(), &st) != 0, "DELETE left the file");
	CHECK(program(firstUser) == empty, "DELETE left the program");
	e->dispatcher(e, effClose, 0, 0, nullptr, 0);
	std::printf("presets: %d failure(s)\n", fails);
	return fails ? 1 : 0;
}
