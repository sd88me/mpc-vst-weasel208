// Offline checks of the engine: every factory program makes a finite, audible, unclipped sound; tuning; the three gate modes;
// the folder adds harmonics; render cost.   engine_test OUTDIR  (writes demo.wav)
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "../src/m208/presets_factory.h"
#include "../src/patch_map.h"

using namespace w208;

static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL: " __VA_ARGS__); std::printf("\n"); } } while (0)
constexpr float kSr = 44100.0f;

static std::vector<float> defaults()
{
	std::vector<float> v;
	for (int i = 0; i < kNumParams; ++i)
		v.push_back(kParams[i].def);
	return v;
}

static std::vector<float> preset(int n)
{
	std::vector<float> v = defaults();
	std::string body = kFactoryPresets[n].values;
	for (char *t = std::strtok(&body[0], " "); t; t = std::strtok(nullptr, " ")) {
		char *eq = std::strchr(t, '=');
		*eq = 0;
		bool found = false;
		for (int i = 0; i < kNumParams; ++i)
			if (!std::strcmp(kParams[i].id, t)) {
				v[size_t(i)] = float(std::atof(eq + 1));
				found = true;
			}
		CHECK(found, "unknown id %s", t);
	}
	return v;
}

static Patch toP(const std::vector<float> &v)
{
	return toPatch([&v](int i) { return v[size_t(i)]; });
}

// hold `note` for onS seconds, then release; returns mono
static std::vector<float> run(const std::vector<float> &v, int note, float onS, float totalS, bool playing = true, int right = 0)
{
	Engine e;
	e.patch = toP(v);
	e.prepare(kSr, 128);
	std::vector<float> out, l(128), r(128);
	const int total = int(totalS * kSr), off = int(onS * kSr);
	double ppq = 0;
	for (int at = 0; at < total; at += 128) {
		Event ev[2];
		int n = 0;
		if (at == 0)
			ev[n++] = Event{0, {0x90, uint8_t(note), 100}};
		if (at <= off && off < at + 128)
			ev[n++] = Event{off - at, {0x80, uint8_t(note), 0}};
		e.setTransport(120, playing, ppq);
		e.render(l.data(), r.data(), 128, ev, n);
		ppq += 128.0 / kSr * 2.0;
		out.insert(out.end(), (right ? r : l).begin(), (right ? r : l).end());
	}
	return out;
}

static float peak(const std::vector<float> &x, size_t a = 0, size_t b = 0)
{
	float p = 0;
	for (size_t i = a; i < (b ? b : x.size()); ++i)
		p = std::max(p, std::fabs(x[i]));
	return p;
}

static float rms(const std::vector<float> &x, float from, float to)
{
	double s = 0;
	const size_t a = size_t(from * kSr), b = std::min(x.size(), size_t(to * kSr));
	for (size_t i = a; i < b; ++i)
		s += double(x[i]) * x[i];
	return float(std::sqrt(s / double(b - a)));
}

// amplitude of one frequency over a window (Hann)
static float tone(const std::vector<float> &x, float hz, float from, float len)
{
	const size_t a = size_t(from * kSr), n = size_t(len * kSr);
	double re = 0, im = 0;
	for (size_t i = 0; i < n; ++i) {
		const double w = 0.5 - 0.5 * std::cos(2 * M_PI * double(i) / double(n)), ph = 2 * M_PI * hz * double(i) / kSr;
		re += w * x[a + i] * std::cos(ph);
		im += w * x[a + i] * std::sin(ph);
	}
	return float(4.0 * std::sqrt(re * re + im * im) / double(n));
}

static void writeWav(const std::string &path, const std::vector<float> &x)
{
	FILE *f = std::fopen(path.c_str(), "wb");
	if (!f)
		return;
	auto u32 = [f](uint32_t v) { std::fwrite(&v, 4, 1, f); };
	auto u16 = [f](uint16_t v) { std::fwrite(&v, 2, 1, f); };
	std::fwrite("RIFF", 4, 1, f);
	u32(uint32_t(36 + x.size() * 2));
	std::fwrite("WAVEfmt ", 8, 1, f);
	u32(16), u16(1), u16(1), u32(uint32_t(kSr)), u32(uint32_t(kSr) * 2), u16(2), u16(16);
	std::fwrite("data", 4, 1, f);
	u32(uint32_t(x.size() * 2));
	for (float v : x)
		u16(uint16_t(int16_t(clampf(v, -1, 1) * 32767)));
	std::fclose(f);
}

int main(int argc, char **argv)
{
	std::vector<float> demo;

	// Init: concert pitch, and silence after release
	{
		const auto x = run(defaults(), 57, 1.0f, 4.0f); // A3 = 220 Hz
		const float at = tone(x, 220, 0.3f, 0.6f), flat = tone(x, 213, 0.3f, 0.6f);
		CHECK(at > 0.05f && at > flat * 20, "Init A3 is not 220 Hz (%f, %f)", at, flat);
		CHECK(peak(x, size_t(3.5f * kSr)) < 1e-3f, "Init still sounding after release (%f)", peak(x, size_t(3.5f * kSr)));
		std::printf("Init: 220 Hz amp %.3f, peak %.3f\n", at, peak(x));
	}
	// TIMBRE folds: harmonics rise
	{
		auto v = defaults();
		float h[2][2];
		for (int k = 0; k < 2; ++k) {
			v[kP_tim] = k ? 10.0f : 0.0f;
			const auto x = run(v, 57, 1.0f, 1.0f);
			h[k][0] = tone(x, 220, 0.3f, 0.6f);
			h[k][1] = tone(x, 1100, 0.3f, 0.6f) + tone(x, 1540, 0.3f, 0.6f) + tone(x, 1980, 0.3f, 0.6f);
			std::printf("timbre %2d: fundamental %.4f, h5+h7+h9 %.4f, rms %.3f\n", k * 10, h[k][0], h[k][1], rms(x, .3f, .9f));
		}
		CHECK(h[0][1] < h[0][0] * 0.1f, "timbre 0 is not near a sine");
		CHECK(h[1][1] > h[0][1] * 5, "timbre 10 adds no harmonics");
	}
	// FM depth follows the manual's example (INDEX .2: about +-25 Hz at 440) and reaches full depth at 1.0
	{
		const float lo = fmDepth(0.2f) * 440.0f, hi = fmDepth(1.0f);
		std::printf("FM: index .2 = +-%.1f Hz at 440; index 1.0 = %.0f %% of the carrier\n", lo, hi * 100);
		CHECK(lo > 18 && lo < 35 && hi > 0.8f && hi < 1.2f, "FM calibration");
		std::printf("waveshape share at knob 2, 5, 10: %.2f %.2f %.2f\n", waveshapeShare(.2f), waveshapeShare(.5f), waveshapeShare(1.0f));
	}
	CHECK(std::fabs(amGain(0.0f, -1.0f) - 1.0f) < 1e-6f && std::fabs(amGain(0.5f, 1.0f) - 2.0f) < 1e-6f &&
	      std::fabs(amGain(1.0f, 1.0f) - 1.0f) < 1e-6f && std::fabs(amGain(1.0f, 0.0f)) < 1e-6f, "AM law");
	// the spring's decay: how long its tail takes to fall 60 dB
	{
		Spring sp;
		sp.prepare(44100);
		double peak = 0, rt = 0, e = 0;
		for (int i = 0, n = 0; i < 44100 * 5; ++i) {
			const float y = sp.process(i == 0 ? 1.0f : 0.0f);
			e += double(y) * y;
			if (++n == 2205) {
				peak = std::max(peak, e);
				if (e > peak * 1e-6)
					rt = i / 44100.0;
				e = 0;
				n = 0;
			}
		}
		std::printf("spring: 60 dB down after %.2f s\n", rt);
		CHECK(rt > 1.75 && rt < 3.0, "spring decay %.2f s", rt);
	}
	// aliasing: A6 (1760 Hz) fully folded; where harmonics 23, 21 and 19 would fold back to
	{
		auto v = defaults();
		v[kP_tim] = 10;
		const auto x = run(v, 93, 1.0f, 1.0f);
		const float f = tone(x, 1760, .3f, .6f), a = std::max(tone(x, 3620, .3f, .6f), std::max(tone(x, 7140, .3f, .6f), tone(x, 10660, .3f, .6f)));
		std::printf("aliasing at 1760 Hz, timbre 10: %.1f dB below the fundamental\n", 20 * std::log10(f / std::max(a, 1e-9f)));
		CHECK(a < f * 0.02f, "aliasing above -34 dB");
	}
	// velocity as pressure: stops after release
	{
		auto v = defaults();
		v[kP_pressure_from] = 1;
		v[kP_pin_levela_env] = 0;
		v[kP_pin_levela_pres] = 1;
		const auto x = run(v, 57, 0.5f, 3.0f);
		CHECK(peak(x, size_t(2.8f * kSr)) < 1e-3f && peak(x) > 0.05f, "velocity pressure hangs");
	}
	// gate modes: level and brightness with the level held
	{
		const char *name[3] = {"lowpass", "combination", "vca"};
		for (int m = 0; m < 3; ++m)
			for (float lv : {3.0f, 7.0f, 10.0f}) {
				auto v = defaults();
				v[kP_g1_mode] = float(m);
				v[kP_g1_cv] = 0;
				v[kP_g1] = lv;
				v[kP_wave_sel] = 1;
				v[kP_waveshape] = 10;
				const auto x = run(v, 57, 1.0f, 1.0f);
				std::printf("gate %-11s level %4.1f: 220 %.4f  2860 %.5f\n", name[m], lv, tone(x, 220, .5f, .4f), tone(x, 2860, .5f, .4f));
				CHECK(peak(x) < 1.0f && tone(x, 220, .5f, .4f) < 1.0f, "gate unstable");
			}
	}
	// every program
	float worst = 0;
	for (int n = 0; n < kNumFactoryPresets; ++n) {
		const auto v = preset(n);
		const auto t0 = std::chrono::steady_clock::now();
		const auto x = run(v, 57, 2.5f, 4.0f);
		const float cost = std::chrono::duration<float>(std::chrono::steady_clock::now() - t0).count() / 4.0f;
		worst = std::max(worst, cost);
		bool finite = true;
		for (float s : x)
			finite = finite && std::isfinite(s);
		const float p = peak(x), r = rms(x, 0, 2.5f);
		std::printf("%-20s peak %.3f rms %.3f tail %.4f cost %.1f%%\n", kFactoryPresets[n].name, p, r, rms(x, 3.5f, 4.0f), cost * 100);
		CHECK(finite, "%s: not finite", kFactoryPresets[n].name);
		CHECK(r > 0.005f, "%s: silent", kFactoryPresets[n].name);
		CHECK(p < 0.99f, "%s: clips", kFactoryPresets[n].name);
		demo.insert(demo.end(), x.begin(), x.end());
	}
	if (argc > 1)
		writeWav(std::string(argv[1]) + "/demo.wav", demo);
	std::printf("worst render cost %.1f%% of real time on this machine; %d failure(s)\n", worst * 100, fails);
	return fails ? 1 : 0;
}
