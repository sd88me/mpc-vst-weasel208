// Weasel-208: the audio circuits. Component values are from the Buchla 208 drawings B2080-1A .. -12A (docs/circuit.md names the
// drawing for each); everything marked "assumed" has no value on them.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace w208 {

constexpr float kPi = 3.14159265358979f;

inline float clampf(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }

// Linear interpolation over evenly spaced points (a printed scale).
inline float scalePoints(const float *p, int n, float x01)
{
	const float t = clampf(x01, 0.0f, 1.0f) * float(n - 1);
	const int i = std::min(int(t), n - 2);
	return p[i] + (p[i + 1] - p[i]) * (t - float(i));
}

inline float polyBlep(float t, float dt)
{
	if (t < dt) {
		const float x = t / dt;
		return x + x - x * x - 1.0f;
	}
	if (t > 1.0f - dt) {
		const float x = (t - 1.0f) / dt;
		return x * x + x + x + 1.0f;
	}
	return 0.0f;
}

// ---- the TIMBRE circuit (drawing 9) -------------------------------------------------------------------------------------
// An op-amp whose gain the TIMBRE voltage sets (JFET Q6 across R21 6.8k, R20 33k), then five op-amps that each do nothing until
// their output hits the rail (a dead zone of Vsat * Rin / 150k), summed with alternating sign and limited by two diodes across
// the last summer's 150k. The five-cell sum from the input voltage to the output is memoryless: it is tabulated once, and read
// with first-order antiderivative anti-aliasing.
class Folder {
public:
	static constexpr int kSize = 8192;
	static constexpr float kMaxIn = 13.0f; // RC4136 swing on +-15 V (assumed)

	void build()
	{
		f_.resize(kSize + 1);
		F_.resize(kSize + 1);
		for (int i = 0; i <= kSize; ++i)
			f_[size_t(i)] = float(transfer(-double(kMaxIn) + 2.0 * double(kMaxIn) * i / kSize));
		const double h = 2.0 * double(kMaxIn) / kSize;
		F_[0] = 0.0;
		for (int i = 1; i <= kSize; ++i)
			F_[size_t(i)] = F_[size_t(i - 1)] + 0.5 * h * double(f_[size_t(i)] + f_[size_t(i - 1)]);
	}

	// Volts in (the gain stage's output) to volts out.
	static double transfer(double v)
	{
		const double vsat = 13.0; // assumed
		struct Cell { double rin, rf, ro, sign; };
		static const Cell cells[5] = {
			{10e3, 150e3, 100e3, 1.0},                                  // R25, R27, R26
			{49.9e3, 150e3, 1.0 / (1.0 / 49.9e3 + 1.0 / 390e3), 1.0},   // R28, R32, R29 || R33
			{91e3, 150e3, 18e3, 1.0},                                   // R31, R34, R35
			{30e3, 150e3, 1.0 / (1.0 / 75e3 + 1.0 / 1.5e6), -1.0},      // R37, R42, R38 || R43
			{68e3, 150e3, 33e3, -1.0},                                  // R41, R44, R45
		};
		double cur = -v / 240e3; // R46, the straight path (through the second summer, so inverted)
		const double s = v < 0 ? -1.0 : 1.0;
		for (const Cell &c : cells) {
			const double excess = std::fabs(v) / c.rin - vsat / c.rf;
			if (excess > 0)
				cur += c.sign * s * excess / (1.0 / c.rin + 1.0 / c.rf + 1.0 / c.ro) / c.ro;
		}
		// last summer: Vo / R30 + diodes (1N457, assumed Is and n) = -cur
		const double is = 1e-9, nvt = 1.9 * 0.02585, rf = 150e3;
		const double target = std::fabs(cur);
		double lo = 0.0, hi = 1.5;
		for (int i = 0; i < 48; ++i) {
			const double m = 0.5 * (lo + hi);
			const double i_ = m / rf + 2.0 * is * std::sinh(m / nvt);
			(i_ > target ? hi : lo) = m;
		}
		return cur > 0 ? -lo : lo;
	}

	float process(float v)
	{
		v = clampf(v, -kMaxIn, kMaxIn);
		const float d = v - x1_;
		const double Fv = antider(v);
		float y;
		if (std::fabs(d) < 1e-3f)
			y = lookup(0.5f * (v + x1_));
		else
			y = float((Fv - F1_) / double(d));
		x1_ = v;
		F1_ = Fv;
		return y;
	}

	void reset()
	{
		x1_ = 0.0f;
		F1_ = antider(0.0f);
	}

private:
	float lookup(float v) const
	{
		const float t = (v + kMaxIn) * (float(kSize) / (2.0f * kMaxIn));
		const int i = std::min(std::max(int(t), 0), kSize - 1);
		return f_[size_t(i)] + (f_[size_t(i + 1)] - f_[size_t(i)]) * (t - float(i));
	}
	double antider(float v) const
	{
		const float t = (v + kMaxIn) * (float(kSize) / (2.0f * kMaxIn));
		const int i = std::min(std::max(int(t), 0), kSize - 1);
		const double a = double(t - float(i)), h = 2.0 * double(kMaxIn) / kSize;
		return F_[size_t(i)] + h * a * (double(f_[size_t(i)]) + 0.5 * a * double(f_[size_t(i + 1)] - f_[size_t(i)]));
	}
	std::vector<float> f_;
	std::vector<double> F_;
	float x1_ = 0.0f;
	double F1_ = 0.0;
};

// ---- vactrols -------------------------------------------------------------------------------------------------------------
// Resistance for an LED current (A), the law of Parker and D'Angelo (DAFx-13).
inline float vactrolOhms(float amps) { return 3.464f / std::exp(1.4f * std::log(std::max(amps, 1.0e-7f))) + 1136.0f; }

// The WAVESHAPE vactrol VT1 against R45 4.7k (drawing 8): the share of the selected wave at the output node, knob 0..1.
// LED current 30 mA x knob^2: assumed.
inline float waveshapeShare(float knob)
{
	if (knob <= 0.0f)
		return 0.0f;
	return 4700.0f / (4700.0f + vactrolOhms(0.030f * knob * knob));
}

// Linear FM depth (fraction of the carrier) for the INDEX control 0..1 (drawings 5, 7): the 7.5 V p-p modulation signal through
// vactrol VT5 into R45 22k || R32 68k, then V / 68k against the converter's 15 V / 330k reference current. The LED current law
// (10 mA x index^2.24) is fitted to the manual's example: INDEX .2 is about +-25 Hz at 440.
inline float fmDepth(float index)
{
	if (index <= 0.0f)
		return 0.0f;
	const float r = vactrolOhms(0.010f * std::exp(2.24f * std::log(index)));
	return 3.75f * 16600.0f / (16600.0f + r) * (330.0f / (68.0f * 15.0f));
}

// ---- oscillator cores (drawings 6, 9) ------------------------------------------------------------------------------------
// An integrator and a comparator. The charging and discharging currents come from resistor pairs (1 %), so the rise is not quite
// the length of the fall: `rise` is its share of the period.
inline float coreTriangle(float phase, float rise)
{
	return phase < rise ? 2.0f * phase / rise - 1.0f : 1.0f - 2.0f * (phase - rise) / (1.0f - rise);
}
inline float coreSquare(float phase, float rise, float dt)
{
	return (phase < rise ? 1.0f : -1.0f) + polyBlep(phase, dt) - polyBlep(phase >= rise ? phase - rise : phase - rise + 1.0f, dt);
}

// AM (drawing 5): a dry path and a ring-modulated path into one summer, each through its own vactrol. The dry path holds until
// the middle of the INDEX range, where the peaks are twice the carrier ("4.5 -> 9.0 V p-p"), then leaves the ring path alone at
// 1.0 (the manual's "complete ring modulation"). Where the two vactrols cross is assumed.
inline float amGain(float index, float mod)
{
	return std::min(1.0f, 2.0f * (1.0f - index)) + std::min(1.0f, 2.0f * index) * mod;
}

// ---- the sine shaper (drawing 8) ----------------------------------------------------------------------------------------
// The core's triangle through R39 680, JFET Q1 and R38 680, its gate held at half the signal until diodes D1 / D2 clamp it at
// 0.6 V, so the channel stops following and the peaks round off. The "sine adj" trimmer subtracts some of the triangle: here it
// is set for least distortion, which leaves about 1.3 %. JFET (pinch-off 1.0 V, Idss 0.8 mA) and 2.9 V triangle: assumed.
class SineShaper {
public:
	static constexpr int kSize = 1024;
	void build()
	{
		f_.resize(kSize + 1);
		for (int i = 0; i <= kSize; ++i)
			f_[size_t(i)] = float(shape(2.9 * i / kSize));
		const float top = f_[kSize];
		for (float &v : f_)
			v /= top;
	}
	// tri -1..1 -> sine -1..1 (odd symmetry: the JFET swaps drain and source)
	float process(float tri) const
	{
		const float t = std::min(std::fabs(tri), 1.0f) * float(kSize);
		const int i = std::min(int(t), kSize - 1);
		const float y = f_[size_t(i)] + (f_[size_t(i + 1)] - f_[size_t(i)]) * (t - float(i));
		return tri < 0 ? -y : y;
	}

private:
	static double shape(double vt)
	{
		const double vp = 1.0, beta = 0.8e-3, clamp = std::min(vt / 2, 0.6);
		double lo = 0, hi = vt / 1360.0;
		for (int k = 0; k < 50; ++k) {
			const double i = 0.5 * (lo + hi), vds = vt - 1360.0 * i, vov = vp + clamp - 680.0 * i;
			const double f = vov <= 0 ? 0 : vds >= vov ? beta * vov * vov : beta * (2 * vov * vds - vds * vds);
			(f > i ? lo : hi) = i;
		}
		return 680.0 * lo + 0.123 * vt;
	}
	std::vector<float> f_;
};

// Warmth: two slowly wandering pitch errors, about 2 cents either way (the cores are not temperature stabilised; size assumed).
struct Drift {
	uint32_t seed;
	float target = 0.0f, value = 0.0f;
	int left = 0;
	explicit Drift(uint32_t s) : seed(s) {}
	// octaves; called once a sample
	float next(float sr)
	{
		if (--left <= 0) {
			left = int(sr * 0.35f);
			seed = seed * 1664525u + 1013904223u;
			target = (float(seed >> 16) / 32768.0f - 1.0f) * (3.0f / 1200.0f);
		}
		value += (target - value) * (2.5f / sr);
		return value;
	}
};

// ---- the COMPLEX OSCILLATOR (drawings 7, 8, 9) --------------------------------------------------------------------------
// A triangle core; the sine is shaped from it and goes through TIMBRE; WAVESHAPE (a vactrol, drawing 8) lets the spike, square
// or triangle take over the output node from that.
struct ComplexOsc {
	static constexpr float kRise = 0.504f; // assumed
	float phase = 0.0f;
	float spike = 0.0f;
	Folder folder;
	SineShaper shaper;
	float lp = 0.0f; // R30 || C3 across the last summer

	void reset()
	{
		phase = 0.0f;
		spike = 0.0f;
		lp = 0.0f;
		folder.reset();
	}

	// hz may be 0 (linear FM stops there). gain: the first stage's; mix: waveshapeShare(); sel: 0 spike, 1 square, 2 triangle.
	float process(float hz, float sr, float gain, float mix, int sel, float spikeDecay, float lpK)
	{
		const float dt = clampf(hz / sr, 0.0f, 0.45f);
		const float before = phase;
		phase += dt;
		if (phase >= 1.0f)
			phase -= 1.0f;
		const float tri = coreTriangle(phase, kRise); // -1..1
		// the JFET sine shaper's output (4 V p-p)
		const float sine = shaper.process(tri);
		// R17 68k into R19 3.3k (|| R18 680k), then the gain stage
		const float folded = folder.process(sine * 2.0f * 0.04607f * gain);
		lp += lpK * (folded - lp);
		const float shaped = lp * (1.0f / 0.45f);
		float wave;
		if (sel == 1) {
			wave = 0.75f * coreSquare(phase, kRise, std::max(dt, 1e-6f));
		} else if (sel == 2) {
			wave = tri;
		} else { // spike: the square's rising edge through C4 910 p / R55 47k, one polarity (D4)
			if (phase < before)
				spike = 1.0f - spikeDecay * 0.5f;
			spike *= spikeDecay;
			wave = spike * 2.0f - 0.08f;
		}
		// the switched wave goes through an amplifier that also subtracts some sine (R29 100k, R58 390k)
		const float picked = 1.256f * wave - 0.256f * sine;
		return (1.0f - mix) * shaped + mix * 1.6f * picked;
	}
};

// ---- the MODULATION OSCILLATOR (drawing 6) ------------------------------------------------------------------------------
struct ModOsc {
	static constexpr float kRise = 0.497f, kStep = 0.04f; // assumed
	float phase = 0.0f;
	void reset() { phase = 0.0f; }
	// -1..1; wave: 0 saw, 1 square, 2 triangle
	float process(float hz, float sr, int wave)
	{
		const float dt = clampf(hz / sr, 0.0f, 0.45f);
		phase += dt;
		if (phase >= 1.0f)
			phase -= 1.0f;
		const float d = std::max(dt, 1e-6f);
		if (wave == 0) {
			// the saw is the triangle with its falling half turned over (a switched inverter): where the halves join, a small step
			const float saw = 2.0f * phase - 1.0f - polyBlep(phase, d);
			const float after = phase >= kRise ? phase - kRise : phase - kRise + 1.0f;
			return saw + (phase >= kRise ? 0.5f : -0.5f) * kStep + 0.5f * kStep * (polyBlep(after, d) - polyBlep(phase, d));
		}
		if (wave == 1)
			return coreSquare(phase, kRise, d);
		return coreTriangle(phase, kRise);
	}
};

// ---- the LOPASS GATE (drawings 10, 11) ----------------------------------------------------------------------------------
// Two vactrols in series, C5 220 p and C6 910 p to ground, C7 4.7 n from the first node to the follower's output (LOWPASS),
// or R35 15k to ground and 1.92x input gain (VOLTAGE CONTROLLED AMP), or neither (COMBINATION). The vactrol's resistance and
// speed follow Parker and D'Angelo, "A Digital Model of the Buchla Lowpass-Gate" (DAFx-13).
class LowpassGate {
public:
	enum Mode { kLowpass = 0, kCombo, kVca };

	void reset()
	{
		cur_ = 0.0f;
		a_ = b_ = u1_ = 0.0f;
		hpX_ = hpY_ = 0.0f;
		r_ = 1e9f;
	}

	// Once per control tick: level 0..10(+) -> LED current -> resistance. dt in seconds.
	void control(float level, float dt)
	{
		const float target = clampf(level, 0.0f, 12.0f) * 0.1f * 5.0e-3f; // 5 mA at 10 (assumed: the LED driver's calibration)
		const float tau = target > cur_ ? 0.012f : 0.25f;
		cur_ += (target - cur_) * (1.0f - std::exp(-dt / tau));
		const float i = std::max(cur_, 2.0e-6f);
		r_ = 3.464f / std::exp(1.4f * std::log(i)) + 1136.0f;
	}

	float lamp() const { return clampf(cur_ / 5.0e-3f, 0.0f, 1.0f); }

	// Coefficients for this resistance, once per control tick.
	void prepare(float sr, Mode mode)
	{
		mode_ = mode;
		const float h2 = 0.5f / sr;
		const float g = 1.0f / r_, gb = 1.0f / 2.2e6f + (mode == kVca ? 1.0f / 15e3f : 0.0f);
		const float c7 = mode == kLowpass ? 4.7e-9f : 0.0f, buf = 0.96f; // follower gain: assumed
		const float m00 = 220e-12f + c7, m01 = -buf * c7, m11 = 910e-12f;
		// (M - h/2 A) x = (M + h/2 A) x1 + h/2 b (u + u1)
		const float l00 = m00 + h2 * 2.0f * g, l01 = m01 - h2 * g, l10 = -h2 * g, l11 = m11 + h2 * (g + gb);
		const float r00 = m00 - h2 * 2.0f * g, r01 = m01 + h2 * g, r10 = h2 * g, r11 = m11 - h2 * (g + gb);
		const float det = 1.0f / (l00 * l11 - l01 * l10);
		const float i00 = l11 * det, i01 = -l01 * det, i10 = -l10 * det, i11 = l00 * det;
		p00_ = i00 * r00 + i01 * r10;
		p01_ = i00 * r01 + i01 * r11;
		p10_ = i10 * r00 + i11 * r10;
		p11_ = i10 * r01 + i11 * r11;
		q0_ = i00 * h2 * g;
		q1_ = i10 * h2 * g;
		gain_ = mode == kVca ? 1.92f : 1.0f;
		buf_ = buf;
		hpK_ = std::exp(-2.0f * kPi * 5.0f / sr); // C8 1 uF into the mixer
	}

	float process(float in)
	{
		const float u = in * gain_;
		const float s = u + u1_;
		const float a = p00_ * a_ + p01_ * b_ + q0_ * s;
		const float b = p10_ * a_ + p11_ * b_ + q1_ * s;
		u1_ = u;
		a_ = a;
		b_ = b;
		const float y = clampf(b * buf_, -6.0f, 6.0f);
		const float hp = hpK_ * (hpY_ + y - hpX_);
		hpX_ = y;
		hpY_ = hp;
		return hp;
	}

private:
	Mode mode_ = kCombo;
	float cur_ = 0.0f, r_ = 1e9f;
	float a_ = 0, b_ = 0, u1_ = 0;
	float p00_ = 0, p01_ = 0, p10_ = 0, p11_ = 0, q0_ = 0, q1_ = 0, gain_ = 1, buf_ = 1;
	float hpK_ = 0.999f, hpX_ = 0, hpY_ = 0;
};

// ---- the spring reverberation -------------------------------------------------------------------------------------------
// Not a circuit model (the drawings give only its drive and return amplifiers): two springs as dispersive all-pass chains in
// feedback loops, at the host rate.
class Spring {
public:
	void prepare(float sr)
	{
		for (int s = 0; s < 2; ++s) {
			Line &l = line_[s];
			l.buf.assign(size_t(sr * (s ? 0.0413f : 0.0331f)) + 1, 0.0f);
			l.at = 0;
			std::memset(l.z, 0, sizeof l.z);
			l.lp = l.fb = 0.0f;
		}
		lpK_ = 1.0f - std::exp(-2.0f * kPi * 4200.0f / sr);
		hpK_ = 1.0f - std::exp(-2.0f * kPi * 150.0f / sr);
		hp_ = 0.0f;
	}

	float process(float in)
	{
		hp_ += hpK_ * (in - hp_);
		const float x = in - hp_;
		float out = 0.0f;
		for (int s = 0; s < 2; ++s) {
			Line &l = line_[s];
			float v = x + l.fb * (s ? 0.885f : 0.90f); // a medium-decay tank: about 2.4 s
			const float c = s ? 0.62f : 0.66f;
			for (int k = 0; k < kStages; ++k) {
				const float y = -c * v + l.z[k];
				l.z[k] = v + c * y;
				v = y;
			}
			const float d = l.buf[l.at];
			l.buf[l.at] = v;
			if (++l.at >= l.buf.size())
				l.at = 0;
			l.lp += lpK_ * (d - l.lp);
			l.fb = l.lp + 1e-20f;
			out += l.lp;
		}
		return out * 0.5f;
	}

private:
	static constexpr int kStages = 32;
	struct Line {
		std::vector<float> buf;
		size_t at = 0;
		float z[kStages] = {0};
		float lp = 0, fb = 0;
	};
	Line line_[2];
	float lpK_ = 0.4f, hpK_ = 0.02f, hp_ = 0.0f;
};

// ---- the RANDOM VOLTAGE SOURCE (drawing 2) ------------------------------------------------------------------------------
// A shift register fed back from stages 1 and 7 (127 states), and four Norton-amplifier DACs, each summing two stages through
// 330k and 680k plus its neighbour's output through 680k, with 150k feedback.
class RandomSource {
public:
	void reset(uint8_t seed = 0x5B)
	{
		reg_ = seed ? seed : 1;
		solve();
	}
	void clock()
	{
		const int fb = (reg_ & 1) ^ ((reg_ >> 6) & 1);
		reg_ = uint8_t((reg_ << 1) | fb);
		if ((reg_ & 0x7F) == 0)
			reg_ |= 1;
		solve();
	}
	float volts(int i) const { return out_[i]; }

private:
	void solve()
	{
		auto bit = [this](int k) { return (reg_ >> k) & 1; };
		// {330k stage, 680k stage}: R11 C / R10 B, R9 A / R12 D, R16 D' / R13 A', R14 B' / R15 C'
		static const int tap[4][2] = {{2, 1}, {0, 3}, {7, 4}, {5, 6}};
		const float high = 14.4f; // a CMOS 1 less the amplifier input's 0.6 V
		for (int pass = 0; pass < 3; ++pass)
			for (int i = 0; i < 4; ++i) {
				const float prev = out_[(i + 3) % 4];
				const float cur = float(bit(tap[i][0])) * high / 330e3f + float(bit(tap[i][1])) * high / 680e3f +
				                  std::max(prev - 0.6f, 0.0f) / 680e3f;
				out_[i] = 150e3f * cur;
			}
	}
	uint8_t reg_ = 0x5B;
	float out_[4] = {0};
};

} // namespace w208
