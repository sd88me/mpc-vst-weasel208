// Weasel-208: a circuit-modelled monophonic "stored program sound source" after the Buchla Model 208 (the Music Easel), as an MPC
// instrument (Akai MPC Plugin SDK). The audio circuits are built from the 1973-74 drawings B2080 (src/m208/dsp.h), the
// control side from those and the 1974 manual (src/m208/engine.h); docs/circuit.md says what is assumed. Not affiliated with
// Buchla.
//
// Parameter order is frozen in params.lock (tools/params.py makes src/params_gen.h): append only.
//
// Presets (as Jupe-6): the PRESET menu lists "Init", the factory programs, then 32 user presets "U01 ..". SAVE opens the drawn
// naming keyboard and writes an MPC preset file; DELETE removes the one saved last. The preset code below is Jupe-6's.
#include "mpc_plugin.h"

#include "m208/engine.h"
#include "m208/presets_factory.h"
#include "params_gen.h"
#include "patch_map.h"
#ifdef W208_PATCH // Beta 2: one scrolling panel with real cables
#include "patch_layout_gen.h"
#include <cmath>
#endif

#include <dirent.h>
#include <strings.h>
#include <sys/stat.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#ifndef W208_NAME
#define W208_NAME "Weasel-208"
#endif
#ifndef W208_UID
#define W208_UID 'W', 'z', '2', '8'
#endif

namespace {

using namespace w208;

constexpr int kFavAdd = kP_fav_add, kFavDel = kP_fav_del, kFavName = kP_fav_name, kKbOpen = kP_kb_open, kKbFirst = kP_kb_1;
constexpr int kFavSlots = 32, kFavNameMax = 20;
constexpr int kNumFactory = 1 + kNumFactoryPresets;
constexpr bool isSetting(int i) { return i < kP_lamp_seq && i != kP_pul_one; } // what the engine and a state hold

long long nowMs()
{
	return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

thread_local int t_pushing = -1; // the parameter the plugin is telling the host about right now (its echo is ignored)

constexpr int kMaxEvents = 512;

struct DenormalGuard {
#if defined(__aarch64__)
	uint64_t saved;
	DenormalGuard()
	{
		asm volatile("mrs %0, fpcr" : "=r"(saved));
		asm volatile("msr fpcr, %0" ::"r"(saved | (1ull << 24)));
	}
	~DenormalGuard() { asm volatile("msr fpcr, %0" ::"r"(saved)); }
#endif
};

} // namespace

class Weasel208Plugin : public mpc::Plugin {
public:
	Weasel208Plugin() : mpc::Plugin(makeInfo())
	{
		for (int i = 0; i < kNumParams; ++i) {
			const ParamDef &d = kParams[i];
			mpc::Param p;
			if (d.kind == 0)
				p = mpc::floatParam(d.id, d.name, d.lo, d.hi, d.def, d.unit, d.dec);
			else if (d.kind == 1) {
				std::vector<std::string> names;
				const char *at = d.choices;
				while (true) {
					const char *nl = std::strchr(at, '\n');
					names.push_back(nl ? std::string(at, nl) : std::string(at));
					if (!nl)
						break;
					at = nl + 1;
				}
				p = mpc::choiceParam(d.id, d.name, names, int(d.def));
			} else
				p = mpc::intParam(d.id, d.name, 0, int(d.hi), 0);
			p.automatable = d.automatable;
			addParam(p);
		}
		addProgram("Init", {});
		for (int i = 0; i < kNumFactoryPresets; ++i)
			addProgram(kFactoryPresets[i].name, {});
		for (int i = 0; i < kFavSlots; ++i)
			addProgram("", {});
		for (int i = 0; i < kNumParams; ++i)
			defaults_.push_back(get(i));
		for (int i = 0; i < kNumFactoryPresets; ++i) {
			std::vector<float> v = defaults_;
			std::string body = kFactoryPresets[i].values;
			parseValues(&body[0], v);
			factory_.push_back(v);
		}
		loadFavs();
		worker_ = std::thread(&Weasel208Plugin::workerMain, this);
	}

	~Weasel208Plugin() override
	{
		quit_.store(true);
		if (worker_.joinable())
			worker_.join();
	}

	void parameterChanged(int index, float plain) override
	{
		if (index < 0 || index >= kNumParams || t_pushing == index)
			return;
		if (isSetting(index) || (index >= kP_lamp_seq && index <= kP_lamp_env))
			return;
#ifdef W208_PATCH
		if (patchParam(index, plain))
			return;
#endif
		localChanged(index, plain);
	}

	bool formatValue(int index, float plain, std::string &out) override
	{
		(void)plain;
#ifdef W208_PATCH
		if (patchText(index, out))
			return true;
#endif
		if (index == kFavName) {
			std::lock_guard<std::mutex> g(favMu_);
			out = kbName_ + "_";
			return true;
		}
		if (index >= kP_lamp_seq || index == kP_pul_one) {
			out = "";
			return true;
		}
		return false;
	}

	void saveExtraState(std::vector<uint8_t> &out) override
	{
		char b[48];
		std::snprintf(b, sizeof b, "W208 prog=%d", currentProgram_);
		out.assign(b, b + std::strlen(b));
	}

	void loadExtraState(const uint8_t *data, size_t size) override
	{
		const std::string s(reinterpret_cast<const char *>(data), size);
		const size_t at = s.find("prog=");
		if (s.compare(0, 5, "W208 ") == 0 && at != std::string::npos) {
			const int prog = std::atoi(s.c_str() + at + 5);
			if (prog >= 0 && prog < kNumFactory + kFavSlots)
				currentProgram_ = prog;
		}
	}

	// effSetChunk (wrapped below): the program re-pick that follows a project load is ignored.
	VstIntPtr setChunk(AEffect *e, VstIntPtr value, void *ptr, VstIntPtr (*orig)(AEffect *, VstInt32, VstInt32, VstIntPtr, void *, float))
	{
		stateAt_.store(nowMs()); // from here the worker holds back: the state's values are coming
		const VstIntPtr r = orig(e, effSetChunk, 0, value, ptr, 0.0f);
		if (r) {
			ignoreProgUntil_.store(nowMs() + 2000);
			stateAt_.store(nowMs());
			wantDisplay_.store(true);
		}
		return r;
	}

	// The MPC picked a program in its PRESET menu. prev = the program before the pick (the framework has stored the new one).
	void programPicked(int prev, int prog)
	{
		if (prog < 0 || prog >= kNumFactory + kFavSlots)
			return;
		if (nowMs() < ignoreProgUntil_.load() || prog == prev) {
			currentProgram_ = prev;
			return;
		}
		std::vector<float> vals;
		if (prog == 0)
			vals = defaults_;
		else if (prog < kNumFactory)
			vals = factory_[size_t(prog - 1)];
		else {
			std::lock_guard<std::mutex> g(favMu_);
			const Fav &f = favs_[size_t(prog - kNumFactory)];
			if (!f.used)
				return;
			vals = f.values;
		}
		applyValues(vals);
	}

	void prepare(double sampleRate, int maxBlockSize) override
	{
		maxBlock_ = maxBlockSize > 0 ? maxBlockSize : 512;
		// Gen1 (32-bit) runs the circuits at twice the host rate, Gen2 at four times.
		engine_.oversample = sizeof(void *) == 4 ? 2 : 4;
		engine_.patch = patch();
		engine_.prepare(sampleRate, maxBlock_);
		left_.assign(size_t(maxBlock_), 0.0f);
		right_.assign(size_t(maxBlock_), 0.0f);
	}

	void reset() override { engine_.allNotesOff(); }

	void process(mpc::ProcessContext &ctx) override
	{
		[[maybe_unused]] DenormalGuard guard;
		const int n = ctx.numFrames;
		if (n > int(left_.size()))
			return;
		engine_.patch = patch();
		const mpc::Transport &t = ctx.transport;
		engine_.setTransport(t.tempoValid ? t.bpm : 0.0, t.playing, t.ppqValid ? t.ppqPos : 0.0);
		if (oneShot_.exchange(false))
			engine_.fireOne();
		int nev = 0;
		for (int i = 0; i < ctx.numMidiEvents && nev < kMaxEvents; ++i) {
			const mpc::MidiEvent &m = ctx.midi[i];
			if (m.size < 2 || m.status() < 0x80 || m.status() >= 0xF0)
				continue;
			Event &ev = events_[nev++];
			ev.frame = std::min(std::max(m.sampleOffset, 0), n - 1);
			ev.b[0] = m.data[0];
			ev.b[1] = m.data[1];
			ev.b[2] = m.size > 2 ? m.data[2] : 0;
		}
		engine_.render(left_.data(), right_.data(), n, events_, nev);
		if (ctx.numOutputs > 0)
			std::memcpy(ctx.outputs[0], left_.data(), sizeof(float) * size_t(n));
		if (ctx.numOutputs > 1)
			std::memcpy(ctx.outputs[1], right_.data(), sizeof(float) * size_t(n));
		lampSeq_.store(engine_.seqLamp(), std::memory_order_relaxed);
		lampPul_.store(engine_.pulserLamp(), std::memory_order_relaxed);
		lampEnv_.store(engine_.envLamp(), std::memory_order_relaxed);
	}

private:
	static mpc::PluginInfo makeInfo()
	{
		mpc::PluginInfo info;
		info.name = W208_NAME;
		info.vendor = "sd88me";
		static constexpr char uid[4] = {W208_UID};
		info.uniqueId = MPC_FOURCC(uid[0], uid[1], uid[2], uid[3]);
		info.version = 10; // 0.1.0 (plugin.json's version)
		info.isInstrument = true;
		info.numInputs = 0;
		info.numOutputs = 2;
		info.tailSamples = 0;
		return info;
	}

	Patch patch()
	{
		return toPatch([this](int i) { return get(i); });
	}

	struct Fav {
		bool used = false;
		std::string name;
		std::vector<float> values;
		std::string path;
	};

	static bool inPreset(int i) { return kParams[i].inPreset; }

	void applyValues(const std::vector<float> &v)
	{
		for (int i = 0; i < kNumParams && i < int(v.size()); ++i)
			if (inPreset(i))
				values_[size_t(i)]->store(param(i).toNormalised(v[size_t(i)]), std::memory_order_relaxed);
		tellAll_.store(true);
	}

	void pushValue(int i, float plain)
	{
		values_[size_t(i)]->store(param(i).toNormalised(plain), std::memory_order_relaxed);
		tell(i);
	}

	// Spread out the worker's notifications: ModularMPC found that a burst of many hundreds can deadlock MPC itself
	// (device, 2026-12-07). 2000 a second, 32 at once.
	void pace()
	{
		if (std::this_thread::get_id() != worker_.get_id())
			return;
		for (;;) {
			const long long t = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
			paceTokens_ = std::min(32.0f, paceTokens_ + float(t - paceAt_) * 2000.0f / 1e6f);
			paceAt_ = t;
			if (paceTokens_ >= 1.0f) {
				paceTokens_ -= 1.0f;
				return;
			}
			std::this_thread::sleep_for(std::chrono::microseconds(200));
		}
	}

	void tell(int i)
	{
		pace();
		t_pushing = i;
		notifyHostParameterChanged(i);
		t_pushing = -1;
	}

	void workerMain()
	{
		while (!quit_.load()) {
#ifdef W208_PATCH
			std::this_thread::sleep_for(std::chrono::milliseconds(4));
#else
			std::this_thread::sleep_for(std::chrono::milliseconds(10));
#endif
			tickOnce();
		}
	}

	void tickOnce()
	{
		const long long now = nowMs();
		for (int i = kP_pul_one; i < kNumParams; ++i)
			if (release_[i].exchange(false)) {
				held_[i].store(false);
				pushValue(i, 0.0f);
			}
		if (tellAll_.exchange(false)) { // a program pick: every setting moved
			for (int i = 0; i < kNumParams; ++i)
				if (isSetting(i))
					tell(i);
			wantDisplay_.store(true);
		}
		if (now - lastLamp_ >= 50) { // the panel's lamps, at most 20 times a second, only when they change
			lastLamp_ = now;
			const int s = lampSeq_.load(), p = lampPul_.load(), e = lampEnv_.load();
			if (s != shownSeq_)
				pushValue(kP_lamp_seq, float(shownSeq_ = s));
			if (p != shownPul_)
				pushValue(kP_lamp_pul, float(shownPul_ = p));
			if (e != shownEnv_)
				pushValue(kP_lamp_env, float(shownEnv_ = e));
		}
#ifdef W208_PATCH
		patchTick(now);
#endif
		if (!kbOpen_.load() && get(kKbOpen) >= 0.5f && now - stateAt_.load() > 500)
			kbDirty_.store(true);
		if (favDirty_.exchange(false)) {
			writeQueuedXpl();
			scanUser(true);
			lastScan_ = now;
			wantDisplay_.store(true);
		}
		if (now - lastScan_ >= 3000) {
			lastScan_ = now;
			if (scanUser(false))
				wantDisplay_.store(true);
		}
		if (now - stateAt_.load() > 500 && kbDirty_.exchange(false)) {
			pushValue(kKbOpen, kbOpen_.load() ? 1.0f : 0.0f);
			counter_ = (counter_ + 1) % 1024;
			pushValue(kFavName, float(counter_));
			wantDisplay_.store(true);
		}
		if (wantDisplay_.load() && now - lastDisplay_ >= 100) {
			wantDisplay_.store(false);
			lastDisplay_ = now;
			requestDisplayUpdate();
		}
	}

	// The PRESET picker's U01 .. U32 are the user's preset files: <drive>/MPC Documents/Plugin Presets/Instruments/<plugin folder>/*.xpl.
	// The MPC's own save icon and this plugin's SAVE both write there. Sorted by name; read here, rescanned when the folder changes.
	static std::string readAll(const std::string &path)
	{
		std::string out;
		if (FILE *f = std::fopen(path.c_str(), "rb")) {
			char b[4096];
			size_t n;
			while ((n = std::fread(b, 1, sizeof b, f)) > 0 && out.size() < (1u << 20))
				out.append(b, n);
			std::fclose(f);
		}
		return out;
	}

	static std::vector<uint8_t> decodeBase64(const std::string &t)
	{
		std::vector<uint8_t> o;
		uint32_t acc = 0;
		int bits = 0;
		for (char c : t) {
			int v;
			if (c >= 'A' && c <= 'Z') v = c - 'A';
			else if (c >= 'a' && c <= 'z') v = c - 'a' + 26;
			else if (c >= '0' && c <= '9') v = c - '0' + 52;
			else if (c == '+') v = 62;
			else if (c == '/') v = 63;
			else continue;
			acc = (acc << 6) | uint32_t(v);
			bits += 6;
			if (bits >= 8) {
				bits -= 8;
				o.push_back(uint8_t(acc >> bits));
				acc &= (1u << bits) - 1;
			}
		}
		return o;
	}

	// JUCE's own base 64 (what the MPC writes in <state>): "<size>.<data>", six bits at a time, low bits first.
	static std::vector<uint8_t> decodeJuceBase64(const std::string &t)
	{
		static const char *chars = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+";
		const size_t dot = t.find('.');
		if (dot == std::string::npos)
			return {};
		const size_t size = size_t(std::atoi(t.c_str()));
		if (size == 0 || size > (1u << 20))
			return {};
		std::vector<uint8_t> o(size, 0);
		size_t k = 0;
		for (size_t i = dot + 1; i < t.size(); ++i, ++k) {
			const char *c = std::strchr(chars, t[i]);
			if (!c || !*c)
				continue;
			const int v = int(c - chars);
			for (int b = 0; b < 6; ++b) {
				const size_t pos = k * 6 + size_t(b);
				if ((pos >> 3) < size && ((v >> b) & 1))
					o[pos >> 3] |= uint8_t(1u << (pos & 7));
			}
		}
		return o;
	}

	static std::string between(const std::string &t, const char *open, const char *close)
	{
		const size_t a = t.find(open);
		if (a == std::string::npos)
			return "";
		const size_t b = t.find(close, a + std::strlen(open));
		return b == std::string::npos ? "" : t.substr(a + std::strlen(open), b - a - std::strlen(open));
	}

	bool parseXpl(const std::string &path, std::vector<float> &vals)
	{
		const std::string text = readAll(path);
		std::vector<uint8_t> bank;
		const std::string s64 = between(text, "<state64>", "</state64>"), sj = between(text, "<state>", "</state>");
		if (!s64.empty())
			bank = decodeBase64(s64);
		else if (!sj.empty())
			bank = decodeJuceBase64(sj);
		if (bank.size() < 160 + 12 || std::memcmp(bank.data(), "CcnK", 4) != 0 || std::memcmp(bank.data() + 8, "FBCh", 4) != 0)
			return false;
		const uint8_t *c = bank.data() + 160;
		const size_t n = bank.size() - 160;
		if (n < 12 || std::memcmp(c, "MPCP", 4) != 0)
			return false;
		auto u32 = [&](size_t at) { return uint32_t(c[at]) | uint32_t(c[at + 1]) << 8 | uint32_t(c[at + 2]) << 16 | uint32_t(c[at + 3]) << 24; };
		const uint32_t version = u32(4), count = u32(8);
		size_t pos = 12;
		vals = defaults_;
		for (uint32_t k = 0; k < count; ++k) {
			if (pos + 1 > n)
				return false;
			const size_t idLen = c[pos++];
			const size_t step = 4 + (version >= 2 ? 4 : 0);
			if (pos + idLen + step > n)
				return false;
			const std::string id(reinterpret_cast<const char *>(c + pos), idLen);
			pos += idLen;
			float plain;
			const uint32_t raw = u32(pos);
			std::memcpy(&plain, &raw, 4);
			pos += step;
			for (int i = 0; i < kNumParams; ++i)
				if (inPreset(i) && id == param(i).id)
					vals[size_t(i)] = std::min(std::max(plain, param(i).min), param(i).max);
		}
		return true;
	}

	// The MPC's PRESET picker lists the plugin's own Presets/ folder, not the user-preset folder: each user preset is copied there as
	// "100-User-<name>.xpl" (a folder "User" in the picker), and a copy whose preset is gone is removed.
	void mirrorUser(const std::string &dir, const std::vector<std::string> &files)
	{
		const std::string pdir = mpc::detail::computePluginFolder() + "/Presets";
		struct stat st0;
		if (dir.empty() || ::stat(pdir.c_str(), &st0) != 0)
			return;
		auto mirrorName = [](const std::string &n) {
			std::string m = n.substr(0, n.size() - 4);
			for (char &c : m)
				if (c == '-')
					c = ' ';
			return "100-User-" + m + ".xpl";
		};
		std::vector<std::string> want;
		for (const std::string &n : files) {
			const std::string m = mirrorName(n);
			want.push_back(m);
			const std::string src = readAll(dir + "/" + n), dst = pdir + "/" + m;
			if (src.empty() || readAll(dst) == src)
				continue;
			if (FILE *f = std::fopen((dst + ".tmp").c_str(), "wb")) {
				const bool ok = std::fwrite(src.data(), 1, src.size(), f) == src.size();
				if (std::fclose(f) == 0 && ok)
					std::rename((dst + ".tmp").c_str(), dst.c_str());
				else
					std::remove((dst + ".tmp").c_str());
			}
		}
		if (DIR *d = ::opendir(pdir.c_str())) {
			std::vector<std::string> stale;
			while (dirent *e = ::readdir(d)) {
				const std::string n = e->d_name;
				if (n.compare(0, 9, "100-User-") == 0 && n.size() > 13 && n.compare(n.size() - 4, 4, ".xpl") == 0 &&
				    std::find(want.begin(), want.end(), n) == want.end())
					stale.push_back(n);
			}
			::closedir(d);
			for (const std::string &n : stale)
				std::remove((pdir + "/" + n).c_str());
		}
	}

	bool scanUser(bool force) // true when the list of user presets changed
	{
		const std::string dir = userPresetDir();
		std::vector<std::string> files;
		if (!dir.empty())
			if (DIR *d = ::opendir(dir.c_str())) {
				while (dirent *e = ::readdir(d)) {
					const std::string n = e->d_name;
					if (n.size() > 4 && ::strcasecmp(n.c_str() + n.size() - 4, ".xpl") == 0)
						files.push_back(n);
				}
				::closedir(d);
			}
		std::sort(files.begin(), files.end(), [](const std::string &a, const std::string &b) { return ::strcasecmp(a.c_str(), b.c_str()) < 0; });
		mirrorUser(dir, files);
		std::string sig;
		for (const std::string &n : files) {
			struct stat st;
			if (::stat((dir + "/" + n).c_str(), &st) == 0)
				sig += n + ":" + std::to_string((long long)st.st_size) + ":" + std::to_string((long long)st.st_mtime) + "|";
		}
		if (!force && sig == userSig_)
			return false;
		userSig_ = sig;
		std::vector<Fav> next(kFavSlots);
		int slot = 0;
		for (const std::string &n : files) {
			if (slot >= kFavSlots)
				break;
			Fav v;
			v.path = dir + "/" + n;
			if (!parseXpl(v.path, v.values))
				continue;
			v.name = n.substr(0, n.size() - 4);
			if (v.name.size() > size_t(kFavNameMax))
				v.name.resize(size_t(kFavNameMax));
			v.used = true;
			next[size_t(slot++)] = v;
		}
		std::lock_guard<std::mutex> g(favMu_);
		favs_ = next;
		for (int i = 0; i < kFavSlots; ++i)
			nameProgram(i);
		return true;
	}

	// The SDK's installers write the library's path into each Presets/*.xpl; a folder copied by hand still has the placeholder
	// "@LIBRARY@", and the MPC loads a preset only when that path is the library's own. So the plugin fixes its files at load
	// (the picker shows them from the next load on).
	void retargetPresets()
	{
		const std::string folder = mpc::detail::computePluginFolder(), lib = mpc::detail::libraryPath();
		if (folder.empty() || lib.empty())
			return;
		DIR *d = ::opendir((folder + "/Presets").c_str());
		if (!d)
			return;
		std::vector<std::string> files;
		while (dirent *e = ::readdir(d)) {
			const std::string n = e->d_name;
			if (n.size() > 4 && ::strcasecmp(n.c_str() + n.size() - 4, ".xpl") == 0)
				files.push_back(folder + "/Presets/" + n);
		}
		::closedir(d);
		const std::string marker = "@LIBRARY@", path = xmlText(lib);
		for (const std::string &f : files) {
			std::string t = readAll(f);
			size_t at = t.find(marker);
			if (at == std::string::npos)
				continue;
			for (; at != std::string::npos; at = t.find(marker, at + path.size()))
				t.replace(at, marker.size(), path);
			if (FILE *o = std::fopen((f + ".tmp").c_str(), "wb")) {
				const bool ok = std::fwrite(t.data(), 1, t.size(), o) == t.size();
				if (std::fclose(o) == 0 && ok)
					std::rename((f + ".tmp").c_str(), f.c_str());
				else
					std::remove((f + ".tmp").c_str());
			}
		}
	}

	void loadFavs()
	{
		retargetPresets();
		{
			std::lock_guard<std::mutex> g(favMu_);
			favs_.assign(kFavSlots, Fav());
		}
		scanUser(true);
	}

	// ---- the MPC's preset browser: SAVE also writes <drive>/MPC Documents/Plugin Presets/Instruments/<plugin folder>/<name>.xpl,
	// the MPC's own user-preset file (a plugin state in a VST bank, base 64; the MPC matches it on the library path and uid).
	static std::string b64(const std::vector<uint8_t> &d)
	{
		static const char *t = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
		std::string o;
		for (size_t i = 0; i < d.size(); i += 3) {
			const uint32_t v = (uint32_t(d[i]) << 16) | (i + 1 < d.size() ? uint32_t(d[i + 1]) << 8 : 0) | (i + 2 < d.size() ? d[i + 2] : 0);
			o += t[(v >> 18) & 63];
			o += t[(v >> 12) & 63];
			o += i + 1 < d.size() ? t[(v >> 6) & 63] : '=';
			o += i + 2 < d.size() ? t[v & 63] : '=';
		}
		return o;
	}

	static std::string xmlText(const std::string &s)
	{
		std::string o;
		for (char c : s)
			switch (c) {
			case '&': o += "&amp;"; break;
			case '<': o += "&lt;"; break;
			case '>': o += "&gt;"; break;
			case '"': o += "&quot;"; break;
			default: o += c;
			}
		return o;
	}

	std::string userPresetDir() // "" when the plugin folder is not where the MPC keeps its drives
	{
		const std::string folder = mpc::detail::computePluginFolder(); // <drive>/VST2 Plugins/<Manufacturer - VST - Name>
		const size_t a = folder.rfind('/');
		if (a == std::string::npos || a == 0)
			return "";
		const size_t b = folder.rfind('/', a - 1);
		if (b == std::string::npos || b == 0)
			return "";
		return folder.substr(0, b) + "/MPC Documents/Plugin Presets/Instruments/" + folder.substr(a + 1);
	}

	static void makeDirs(const std::string &path)
	{
		for (size_t i = 1; i <= path.size(); ++i)
			if (i == path.size() || path[i] == '/')
				::mkdir(path.substr(0, i).c_str(), 0755);
	}

	static std::string fileName(const std::string &rawName) // a preset name as its file's
	{
		std::string name;
		for (char c : rawName)
			name += (std::strchr("/\\:*?\"<>|-", c) ? ' ' : c);
		return (name.empty() ? std::string("User") : name) + ".xpl";
	}

	void writeXpl(const std::string &rawName, const std::vector<float> &vals)
	{
		const std::string dir = userPresetDir();
		if (dir.empty())
			return;
		const std::string name = fileName(rawName).substr(0, fileName(rawName).size() - 4);
		// the framework's state chunk: "MPCP" | u32 version 2 | u32 n | { u8 idLen, id, f32 plain, f32 normalised }* | u32 extraLen | extra
		std::vector<uint8_t> chunk, extra;
		auto putU32 = [&chunk](uint32_t v) { for (int i = 0; i < 4; ++i) chunk.push_back(uint8_t(v >> (8 * i))); };
		auto putF32 = [&putU32](float f) { uint32_t v; std::memcpy(&v, &f, 4); putU32(v); };
		chunk.insert(chunk.end(), {'M', 'P', 'C', 'P'});
		putU32(2);
		putU32(uint32_t(kNumParams));
		for (int i = 0; i < kNumParams; ++i) {
			const float x = isSetting(i) ? vals[size_t(i)] : defaults_[size_t(i)];
			const std::string &id = param(i).id;
			chunk.push_back(uint8_t(id.size()));
			chunk.insert(chunk.end(), id.begin(), id.end());
			putF32(x);
			putF32(param(i).toNormalised(x));
		}
		saveExtraState(extra);
		putU32(uint32_t(extra.size()));
		chunk.insert(chunk.end(), extra.begin(), extra.end());
		// the VST bank ('FBCh', big-endian) round it: 160 bytes of header
		std::vector<uint8_t> bank;
		auto be32 = [&bank](uint32_t v) { for (int i = 3; i >= 0; --i) bank.push_back(uint8_t(v >> (8 * i))); };
		bank.insert(bank.end(), {'C', 'c', 'n', 'K'});
		be32(uint32_t(160 + chunk.size() - 8));
		bank.insert(bank.end(), {'F', 'B', 'C', 'h'});
		be32(1);
		be32(info().uniqueId);
		be32(uint32_t(info().version));
		be32(uint32_t(programs_.size()));
		bank.resize(156, 0);
		be32(uint32_t(chunk.size()));
		bank.insert(bank.end(), chunk.begin(), chunk.end());
		const int v = info().version;
		char ver[32], uid[16], when[32];
		std::snprintf(ver, sizeof ver, "%d.%d.%d.%d", v / 1000, v / 100 % 10, v / 10 % 10, v % 10);
		std::snprintf(uid, sizeof uid, "%08x", unsigned(info().uniqueId));
		const std::time_t t = std::time(nullptr);
		std::strftime(when, sizeof when, "%Y-%m-%d-%H-%M", std::localtime(&t));
		makeDirs(dir);
		const std::string path = dir + "/" + name + ".xpl", tmp = path + ".tmp";
		FILE *f = std::fopen(tmp.c_str(), "w");
		if (!f)
			return;
		const bool ok = std::fprintf(f,
			"<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n\n<pluginstate>\n  <version file=\"1\" date=\"%s\"/>\n"
			"  <PLUGIN name=\"%s\" format=\"VST\" category=\"Synth\" manufacturer=\"%s\"\n          version=\"%s\" file=\"%s\"\n"
			"          uid=\"%s\" isInstrument=\"1\" fileTime=\"0\" infoUpdateTime=\"0\"\n          numInputs=\"0\" numOutputs=\"2\" isShell=\"0\"/>\n"
			"  <preset>%s</preset>\n  <state64>%s</state64>\n</pluginstate>\n",
			when, xmlText(info().name).c_str(), xmlText(info().vendor).c_str(), ver, xmlText(mpc::detail::libraryPath()).c_str(), uid,
			xmlText(name).c_str(), b64(bank).c_str()) > 0;
		const bool closed = std::fclose(f) == 0;
		if (ok && closed) {
			std::rename(tmp.c_str(), path.c_str());
			lastSaved_ = path;
		} else
			std::remove(tmp.c_str());
	}

	void writeQueuedXpl() // worker thread
	{
		std::vector<std::pair<std::string, std::vector<float>>> q;
		{
			std::lock_guard<std::mutex> g(favMu_);
			q.swap(xplQueue_);
		}
		std::vector<std::string> del;
		{
			std::lock_guard<std::mutex> g(favMu_);
			del.swap(xplDelete_);
			if (xplDeleteLast_)
				del.push_back(lastSaved_);
			xplDeleteLast_ = false;
		}
		if (!del.empty() && !lastSaved_.empty() && std::find(del.begin(), del.end(), lastSaved_) != del.end())
			lastSaved_.clear();
		for (auto &e : q)
			writeXpl(e.first, e.second);
		for (auto &f : del)
			std::remove(f.c_str());
	}

	// "id=value ..." (plain values) into v; unknown ids are skipped. Modifies text.
	void parseValues(char *text, std::vector<float> &v)
	{
		char *save = nullptr;
		for (char *tok = strtok_r(text, " ", &save); tok; tok = strtok_r(nullptr, " ", &save)) {
			char *eq = std::strchr(tok, '=');
			if (!eq)
				continue;
			*eq = 0;
			for (int i = 0; i < kNumParams; ++i)
				if (isSetting(i) && !std::strcmp(tok, param(i).id.c_str())) {
					const float x = float(std::atof(eq + 1));
					v[size_t(i)] = std::min(std::max(x, param(i).min), param(i).max);
				}
		}
	}

	void nameProgram(int i) // favMu_ held
	{
		char b[8];
		std::snprintf(b, sizeof b, "U%02d ", i + 1);
		programs_[size_t(kNumFactory + i)].name = b + (favs_[size_t(i)].used ? favs_[size_t(i)].name : std::string("--"));
	}

	std::string currentName()
	{
		const int p = currentProgram_;
		if (p == 0)
			return "Init";
		if (p > 0 && p < kNumFactory)
			return kFactoryPresets[p - 1].name;
		std::lock_guard<std::mutex> g(favMu_);
		if (p >= kNumFactory && p < kNumFactory + kFavSlots && favs_[size_t(p - kNumFactory)].used)
			return favs_[size_t(p - kNumFactory)].name;
		return "";
	}

	void closeKeyboard()
	{
		if (kbOpen_.exchange(false))
			kbDirty_.store(true);
	}

	void typeKey(int k) // favMu_ held; k = 0 .. kKbCount - 1
	{
		const int nchars = int(sizeof kKbChars - 1);
		if (k <= nchars) { // a character or space
			if (int(kbName_.size()) >= kFavNameMax)
				return;
			char c = k < nchars ? kKbChars[k] : ' ';
			const bool cap = kbName_.empty() || kbName_.back() == ' ';
			if (c >= 'A' && c <= 'Z') {
				if (cap == kbShift_)
					c = char(c - 'A' + 'a'); // capital at the start and after a space; SHIFT flips the next letter
				kbShift_ = false;
			}
			kbName_ += c;
		} else if (k == nchars + 1) {
			if (!kbName_.empty())
				kbName_.pop_back();
		} else if (k == nchars + 2)
			kbShift_ = !kbShift_;
	}

	void localChanged(int index, float plain)
	{
		if (index == kFavName || index == kKbOpen)
			return; // set by the plugin only
		if (plain < 0.5f) {
			held_[index].store(false);
			return;
		}
		if (held_[index].exchange(true))
			return;
		release_[index].store(true); // a momentary: back to 0 on the next worker pass
		const long long now = nowMs();
		if (now - lastFire_[index] < 250)
			return; // the second report of one tap
		lastFire_[index] = now;
		if (index == kP_pul_one) {
			oneShot_.store(true);
			return;
		}
		if (index >= kKbFirst) {
			if (!kbOpen_.load())
				return;
			const int k = index - kKbFirst, nchars = int(sizeof kKbChars - 1);
			if (k == nchars + 3) {
				closeKeyboard();
				return;
			}
			if (k == nchars + 4) {
				saveTyped();
				return;
			}
			{
				std::lock_guard<std::mutex> g(favMu_);
				typeKey(k);
			}
			kbDirty_.store(true);
			return;
		}
		if (index == kFavAdd) { // open the keyboard on the preset's name; the sound is taken now
			std::vector<float> vals;
			for (int i = 0; i < kNumParams; ++i)
				vals.push_back(get(i));
			std::string name = currentName();
			if (name.size() > size_t(kFavNameMax))
				name.resize(size_t(kFavNameMax));
			{
				std::lock_guard<std::mutex> g(favMu_);
				kbValues_ = vals;
				kbName_ = name;
				kbRename_.clear();
				kbShift_ = false;
			}
			kbOpen_.store(true);
			kbDirty_.store(true);
			return;
		}
		if (index == kFavDel) {
			std::lock_guard<std::mutex> g(favMu_);
			xplDeleteLast_ = true;
			favDirty_.store(true);
		}
	}

	void saveTyped()
	{
		std::string name;
		std::vector<float> vals;
		{
			std::lock_guard<std::mutex> g(favMu_);
			vals = kbValues_;
			name = kbName_;
		}
		std::string renaming;
		{
			std::lock_guard<std::mutex> g(favMu_);
			renaming.swap(kbRename_);
		}
		while (!name.empty() && name.back() == ' ')
			name.pop_back();
		if (name.empty())
			name = "User";
		closeKeyboard();
		{
			std::lock_guard<std::mutex> g(favMu_);
			xplQueue_.push_back({name, vals}); // the worker writes the file, then the PRESET picker re-reads the folder
			if (!renaming.empty()) {           // the old file goes, unless the new name is the same file
				const size_t slash = renaming.rfind('/');
				if (::strcasecmp(renaming.c_str() + (slash == std::string::npos ? 0 : slash + 1), fileName(name).c_str()) != 0)
					xplDelete_.push_back(renaming);
			}
		}
		favDirty_.store(true);
	}

#ifdef W208_PATCH
#include "patch_ui.inc"
#endif

	std::vector<float> defaults_;
	std::vector<std::vector<float>> factory_;
	std::mutex favMu_;
	std::vector<Fav> favs_;
	std::atomic<bool> favDirty_{false}, tellAll_{false}, wantDisplay_{false};
	std::vector<std::pair<std::string, std::vector<float>>> xplQueue_;
	std::vector<std::string> xplDelete_;
	bool xplDeleteLast_ = false;
	std::string userSig_;
	long long lastScan_ = 0, lastLamp_ = 0;
	std::string lastSaved_;
	std::atomic<bool> kbOpen_{false}, kbDirty_{false}, oneShot_{false};
	std::string kbName_, kbRename_;
	std::vector<float> kbValues_;
	bool kbShift_ = false;
	std::atomic<bool> held_[kNumParams] = {};
	std::atomic<bool> release_[kNumParams] = {};
	long long lastFire_[kNumParams] = {0};
	std::atomic<int> lampSeq_{0}, lampPul_{0}, lampEnv_{0};
	int shownSeq_ = 0, shownPul_ = 0, shownEnv_ = 0;
	std::thread worker_;
	float paceTokens_ = 0.0f;
	long long paceAt_ = 0;
	std::atomic<bool> quit_{false};
	std::atomic<long long> ignoreProgUntil_{0}, stateAt_{0};
	int counter_ = 0;
	long long lastDisplay_ = 0;

	Engine engine_;
	int maxBlock_ = 512;
	std::vector<float> left_, right_;
	Event events_[kMaxEvents];
};

// The same entry as MPC_PLUGIN_ENTRY, plus a wrapped effSetChunk and effSetProgram (presets, the re-pick rule).
namespace {
VstIntPtr (*g_origDispatcher)(AEffect *, VstInt32, VstInt32, VstIntPtr, void *, float) = nullptr;

VstIntPtr w208Dispatcher(AEffect *e, VstInt32 opcode, VstInt32 index, VstIntPtr value, void *ptr, float opt)
{
	Weasel208Plugin *p = static_cast<Weasel208Plugin *>(e->object);
	if (opcode == effSetChunk && p)
		return p->setChunk(e, value, ptr, g_origDispatcher);
	if (opcode == effSetProgram && p) {
		const int prev = p->currentProgram();
		const VstIntPtr r = g_origDispatcher(e, opcode, index, value, ptr, opt);
		p->programPicked(prev, int(value));
		return r;
	}
	return g_origDispatcher(e, opcode, index, value, ptr, opt);
}
} // namespace

extern "C" MPC_EXPORT AEffect *VSTPluginMain(audioMasterCallback host)
{
	if (host != nullptr && host(nullptr, audioMasterVersion, 0, 0, nullptr, 0.0f) == 0)
		return nullptr; // host is VST1 only
	AEffect *e = mpc::detail::createEffect(new Weasel208Plugin(), host);
	if (e && !g_origDispatcher)
		g_origDispatcher = e->dispatcher;
	if (e)
		e->dispatcher = w208Dispatcher;
	return e;
}
