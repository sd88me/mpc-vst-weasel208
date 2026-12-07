// Weasel-208: the instrument. The control side (sequencer, envelope, pulser, random source, inverter, the patch field and the
// 218 keyboard's voltages) works in the 208's control volts (0..10) once per host sample; the audio circuits (dsp.h) run
// oversampled. Switch behaviour follows the 1974 manual (A. Strange, "Programming and Metaprogramming in the Electro-Organism").
#pragma once
#include "dsp.h"

namespace w208 {

// The patch field. Rows are the places a banana plug goes in, columns the outputs.
enum Dest { kDPeriod = 0, kDIndex, kDFreq, kDPitch, kDTimbre, kDLevelA, kDLevelB, kDAttack, kDDuration, kDDecay, kDInvIn, kDPortaIn, kNumDest };
enum Src { kSSeq = 0, kSEnv, kSPulser, kSRnd1, kSRnd2, kSRnd3, kSRnd4, kSPressure, kSKey, kSPorta, kSPreset, kSInv, kSModCv, kNumSrc };

enum TrigEG { kEgKeyboard = 0, kEgPulser, kEgSequencer };
enum TrigPulser { kPuKeyboard = 0, kPuSelf, kPuSequencer };
enum TrigSimple { kTrKeyboard = 0, kTrPulser, kTrOff };
enum EnvMode { kEnvSustained = 0, kEnvTransient, kEnvOff };
enum ModMode { kModBalanced = 0, kModAm, kModFm };
enum Routing { kRouteModOsc = 0, kRouteExternal, kRouteSeries };
enum Shift { kShiftOctave = 0, kShiftNone, kShiftPreset };
enum Run { kRunAlways = 0, kRunTransport, kRunKeys };
enum PressureFrom { kPrAftertouch = 0, kPrVelocity, kPrWheel };

// Every setting, in panel units (sliders 0..10).
struct Patch {
	float volume = 7, chanA = 8, chanB = 0, reverb = 0;
	int modKbd = 0, modWave = 2, modMode = kModFm;
	float modFine = 0, idxCv = 0, idx = 0, frqCv = 0, frq = 6;
	int cmpKbd = 1, cmpSign = 0, waveSel = 2;
	float cmpFine = 0, pitchCv = 0, pitch = 0, waveshape = 0, timCv = 0, tim = 0;
	int routing = kRouteSeries, g1Mode = LowpassGate::kVca, g2Mode = LowpassGate::kCombo;
	float g1Cv = 10, g1 = 0, g2Cv = 0, g2 = 0;
	int envTrig = kEgKeyboard, envMode = kEnvSustained;
	float att = 8, dur = 8, dec = 6, attCv = 0, durCv = 0, decCv = 0;
	int pulTrig = kPuKeyboard, pulOff = 0, pulSync = 0;
	float perCv = 0, per = 5;
	int seqTrig = kTrOff, stages = 2; // 0: 3, 1: 4, 2: 5
	int seqPulse[5] = {1, 1, 1, 1, 1};
	float seqV[5] = {0, 2.5f, 5, 7.5f, 10};
	int rndTrig = kTrKeyboard;
	float porta = 0;
	int shift = kShiftNone, presetSel = 1;
	float presetV[3] = {2, 5, 8};
	int pressureFrom = kPrAftertouch, run = kRunKeys, stereo = 0;
	float tune = 0; // cents
	uint16_t pins[kNumDest] = {0};
};

struct Event {
	int frame;
	uint8_t b[3];
};

class Engine {
public:
	Patch patch;
	int oversample = 4;

	void prepare(double sampleRate, int /*maxBlock*/)
	{
		sr_ = float(sampleRate > 1000 ? sampleRate : 44100);
		osc_.folder.build();
		osc_.shaper.build();
		spring_.prepare(sr_);
		outK_ = 1.0f - std::exp(-2.0f * kPi * std::min(10600.0f, 0.4f * sr_) / sr_);
		outL_ = outR_ = 0.0f;
		decim_.prepare(oversample);
		random_.reset();
		reset();
	}

	void reset()
	{
		osc_.reset();
		mod_.reset();
		gate1_.reset();
		gate2_.reset();
		decim_.reset();
		decimR_.reset();
		amMod_ = fmDc_ = 0;
		outL_ = outR_ = 0;
		held_ = 0;
		sustain_ = false;
		envStage_ = 0;
		env_ = 0;
		pulserRunning_ = false;
		ramp_ = 0;
		seqStage_ = 0;
		idxLag_ = 0;
		porta_ = 0;
		pressure_ = 0;
		kbdPulse_ = false;
		bend_ = 0;
		at_ = wheel_ = 0;
		inv_ = 10;
		wasPlaying_ = false;
		std::memset(keyDown_, 0, sizeof keyDown_);
		std::memset(keyHeld_, 0, sizeof keyHeld_);
		stackN_ = 0;
	}

	void allNotesOff()
	{
		held_ = 0;
		stackN_ = 0;
		sustain_ = false;
		std::memset(keyDown_, 0, sizeof keyDown_);
		std::memset(keyHeld_, 0, sizeof keyHeld_);
	}

	void setTransport(double bpm, bool playing, double ppq)
	{
		bpm_ = bpm > 1 ? bpm : 120.0;
		playing_ = playing;
		ppq_ = ppq;
	}

	// the lamps
	int seqLamp() const { return seqStage_; }
	bool pulserLamp() const { return pulserRunning_ && ramp_ > 7.0f; }
	bool envLamp() const { return env_ > 1.0f; }

	// "one": the PULSER MODE switch's momentary position
	void fireOne() { oneShot_ = true; }

	void render(float *left, float *right, int n, const Event *ev, int nev)
	{
		const Patch &p = patch;
		if (playing_ && !wasPlaying_) { // the sequence starts from stage 1 with the transport
			seqStage_ = 0;
			pulserRunning_ = false;
			lastDivision_ = -1;
		}
		wasPlaying_ = playing_;
		const int os = oversample;
		const float osr = sr_ * float(os);
		const float spikeDecay = std::exp(-1.0f / (osr * 43e-6f));
		const float lpK = 1.0f - std::exp(-1.0f / (osr * 7.05e-6f));
		const float smooth = 1.0f - std::exp(-1.0f / (sr_ * 0.008f));
		const double beatsPerSample = bpm_ / 60.0 / double(sr_);
		int e = 0;
		for (int i = 0; i < n; ++i) {
			while (e < nev && ev[e].frame <= i)
				midi(ev[e++].b);
			control(p, playing_ ? ppq_ + beatsPerSample * i : -1.0);

			// smoothed panel controls (a 7-bit host would otherwise zipper)
			sPitch_ += smooth * (pitchOct_ - sPitch_);
			sWave_ += smooth * (p.waveshape * 0.1f - sWave_);
			const float share = waveshapeShare(sWave_);
			sA_ += smooth * (channelLaw(p.chanA * 0.1f) - sA_);
			sB_ += smooth * (channelLaw(p.chanB * 0.1f) - sB_);
			sVol_ += smooth * (p.volume * p.volume * 0.01f - sVol_);
			sRev_ += smooth * (p.reverb * 0.1f - sRev_);

			const float cHz = 55.0f * std::exp2(sPitch_ + driftC_.next(sr_));
			const float mHz = modHz_ * (1.0f + 0.693f * driftM_.next(sr_));
			// the TIMBRE JFET: conductance from none (R21 alone) to 1 / 500 ohm (assumed Ron)
			const float gain = 1.0f + 33e3f * (1.0f / 6.8e3f + timbre_ * 0.1f / 500.0f);
			gate1_.control(levelA_, 1.0f / sr_);
			gate2_.control(levelB_, 1.0f / sr_);
			gate1_.prepare(osr, LowpassGate::Mode(p.g1Mode));
			gate2_.prepare(osr, LowpassGate::Mode(p.g2Mode));
			const float index = idxLag_ * 0.1f;
			const float depth = p.modMode == kModFm ? fmDepth(index) : 0.0f;
			const float amK = 1.0f - std::exp(-2.0f * kPi * 1500.0f / osr); // the modulator's vactrols: assumed bandwidth
			const float fmK = 1.0f - std::exp(-1.0f / (osr * 3.8f));        // C5 56 uF, R32 68k

			float a = 0.0f, b = 0.0f;
			for (int k = 0; k < os; ++k) {
				const float m = mod_.process(mHz, osr, p.modWave);
				float hz = cHz;
				fmDc_ += fmK * (m - fmDc_);
				if (p.modMode == kModFm) // linear FM through C5 into the converter's reference current; it stops at zero
					hz = std::max(0.0f, cHz * (1.0f + depth * (m - fmDc_)));
				float c = osc_.process(hz, osr, gain, share, p.waveSel, spikeDecay, lpK);
				amMod_ += amK * (m - amMod_);
				if (p.modMode == kModAm)
					c *= amGain(index, amMod_);
				const float out1 = gate1_.process(c);
				float in2 = 0.0f;
				if (p.routing == kRouteModOsc)
					in2 = m * 0.7f;
				else if (p.routing == kRouteSeries)
					in2 = out1;
				// kRouteExternal: the preamplifier; nothing is plugged into an instrument plugin
				const float out2 = gate2_.process(in2);
				modOut_ = m;
				decim_.push(out1 * sA_);
				decimR_.push(out2 * sB_);
			}
			a = decim_.pull();
			b = decimR_.pull();

			const float dry = a + b;
			const float wet = spring_.process(dry);
			const float g = sVol_ * 1.5f;
			float l, r;
			if (p.stereo) { // the two gates apart; the spring in the middle
				l = (a * (1.0f - sRev_) + wet * sRev_ * 0.7f) * g;
				r = (b * (1.0f - sRev_) + wet * sRev_ * 0.7f) * g;
			} else
				l = r = (dry * (1.0f - sRev_) + wet * sRev_) * g;
			// the output amplifiers: 150k with 100 p across it (drawing 12), a pole at 10.6 kHz
			outL_ += outK_ * (l - outL_);
			outR_ += outK_ * (r - outR_);
			left[i] = softClip(outL_);
			right[i] = softClip(outR_);
		}
		while (e < nev)
			midi(ev[e++].b);
	}

private:
	// CHANNEL A / B (drawing 12): a 50k pot (taken as linear) into 33k
	static float channelLaw(float k) { return k / (1.0f + 1.515f * k * (1.0f - k)); }

	static float softClip(float x)
	{
		const float y = clampf(x, -1.5f, 1.5f);
		return y - y * y * y * (4.0f / 27.0f);
	}

	// ---- MIDI (the 218's part) ---------------------------------------------------------------------------------------------
	void midi(const uint8_t *m)
	{
		const int type = m[0] & 0xF0, d1 = m[1] & 0x7F, d2 = m[2] & 0x7F;
		if (type == 0x90 && d2 > 0)
			noteOn(d1, d2);
		else if (type == 0x80 || type == 0x90)
			noteOff(d1);
		else if (type == 0xD0)
			at_ = float(d1) / 127.0f;
		else if (type == 0xA0) {
			if (stackN_ && stack_[stackN_ - 1] == d1)
				at_ = float(d2) / 127.0f;
		} else if (type == 0xE0)
			bend_ = float(((d2 << 7) | d1) - 8192) / 8192.0f;
		else if (type == 0xB0) {
			if (d1 == 1)
				wheel_ = float(d2) / 127.0f;
			else if (d1 == 64) {
				sustain_ = d2 >= 64;
				if (!sustain_)
					for (int k = 0; k < 128; ++k)
						if (keyHeld_[k] && !keyDown_[k])
							release(k);
			} else if (d1 == 120 || d1 == 123)
				allNotesOff();
		}
	}

	void noteOn(int note, int vel)
	{
		keyDown_[note] = true;
		if (!keyHeld_[note]) {
			keyHeld_[note] = true;
			++held_;
		}
		remove(note);
		if (stackN_ < kStack)
			stack_[stackN_++] = uint8_t(note);
		note_ = note;
		vel_ = float(vel) / 127.0f;
		at_ = 0.0f;
		kbdPulse_ = true;
	}

	void noteOff(int note)
	{
		keyDown_[note] = false;
		if (!sustain_)
			release(note);
	}

	void release(int note)
	{
		if (!keyHeld_[note])
			return;
		keyHeld_[note] = false;
		--held_;
		remove(note);
		if (stackN_)
			note_ = stack_[stackN_ - 1]; // the voltage holds the last key otherwise
	}

	void remove(int note)
	{
		int w = 0;
		for (int r = 0; r < stackN_; ++r)
			if (stack_[r] != note)
				stack_[w++] = stack_[r];
		stackN_ = w;
	}

	// ---- control voltages --------------------------------------------------------------------------------------------------
	// PERIOD and the envelope's times: the panel's .002 .. 10 s scale (10 at the top is fastest).
	// PERIOD and the envelope's times (10 at the top is fastest): the panel prints .002 .. 10 s; the drawings' calibration tables
	// give what the circuits actually do, the envelope's (drawing 3) and the pulser's (drawing 4).
	static float envSeconds(float slider)
	{
		static const float logS[6] = {1.0f, 0.4314f, 0.1239f, -0.699f, -1.699f, -2.770f}; // 10, 2.7, 1.33, .2, .02, .0017
		return std::pow(10.0f, scalePoints(logS, 6, slider * 0.1f));
	}
	static float pulserSeconds(float slider)
	{
		static const float logS[6] = {1.0f, 0.4771f, 0.1139f, -0.824f, -1.824f, -2.658f}; // 10, 3, 1.3, .15, .015, .0022
		return std::pow(10.0f, scalePoints(logS, 6, slider * 0.1f));
	}

	// A PITCH / FREQUENCY processing slider: how much of a key voltage's interval gets through (the manual, p.11: at 1 the 29
	// keys span a whole step, at 3 an octave, at 7 two and a third octaves = unity). Fully up is 1.2: drawing 7
	// takes a control voltage through 100k into a 1.00 V/octave converter, and the keyboard's 1.2 V/octave through 120k.
	static float pitchGain(float proc)
	{
		static const float g[11] = {0, 0.071f, 0.23f, 0.43f, 0.57f, 0.71f, 0.855f, 1.0f, 1.07f, 1.13f, 1.2f};
		return scalePoints(g, 11, proc * 0.1f);
	}

	void control(const Patch &p, double ppqNow)
	{
		const float dt = 1.0f / sr_;

		// keyboard voltages: 1.2 V per octave, 0 V at the A of 55 Hz (so PITCH at the bottom plays concert pitch)
		float keyV = float(note_ - 33) * 0.1f;
		if (p.shift == kShiftOctave)
			keyV += float(p.presetSel - 1) * 1.2f;
		else if (p.shift == kShiftPreset)
			keyV += p.presetV[p.presetSel] * 0.6f;
		// the 218's pressure falls to zero when the finger lifts, whatever stands in for it here
		const float touch = p.pressureFrom == kPrVelocity ? vel_ : p.pressureFrom == kPrWheel ? wheel_ : at_;
		if (held_ > 0 || p.pressureFrom == kPrWheel)
			pressure_ = 10.0f * touch;
		else
			pressure_ *= 1.0f - dt / 0.08f;
		const float pressure = pressure_;
		const float preset = p.presetV[p.presetSel];

		float src[kNumSrc];
		src[kSSeq] = p.seqV[seqStage_];
		src[kSEnv] = env_;
		src[kSPulser] = ramp_;
		for (int i = 0; i < 4; ++i)
			src[kSRnd1 + i] = random_.volts(i);
		src[kSPressure] = pressure;
		src[kSKey] = keyV;
		src[kSPorta] = porta_;
		src[kSPreset] = preset;
		src[kSInv] = inv_;
		src[kSModCv] = 0.5f + (modOut_ + 1.0f) * 6.0f; // 0.5 .. 12.5 V (drawing 6)

		float cv[kNumDest];
		for (int d = 0; d < kNumDest; ++d) {
			float sum = 0.0f;
			for (uint16_t m = p.pins[d]; m; m &= uint16_t(m - 1))
				sum += src[__builtin_ctz(m)];
			cv[d] = clampf(sum, -2.0f, 20.0f);
		}

		inv_ = p.pins[kDInvIn] ? clampf(10.0f - cv[kDInvIn], 0.0f, 10.0f) : 10.0f;
		const float portaIn = p.pins[kDPortaIn] ? cv[kDPortaIn] : keyV;
		if (p.porta <= 0.05f)
			porta_ = portaIn;
		else { // a linear glide (the manual): a steady slope, so wider intervals take longer. Up to 1.2 s an octave: assumed
			const float most = dt * 1.2f / (p.porta * p.porta * 0.012f);
			porta_ += clampf(portaIn - porta_, -most, most);
		}

		// triggers, in the order the hardware's pulses travel
		const bool kbd = kbdPulse_;
		kbdPulse_ = false;
		const bool allowed = p.run == kRunAlways || (p.run == kRunTransport && playing_) || (p.run == kRunKeys && held_ > 0);

		bool pulse = false;
		const float perSlider = clampf(p.per + p.perCv * 0.1f * cv[kDPeriod], 0.0f, 10.0f);
		static const float kBeats[8] = {0, 4.0f, 2.0f, 1.0f, 0.5f, 1.0f / 3.0f, 0.25f, 0.125f};
		const bool synced = p.pulSync > 0 && p.pulTrig == kPuSelf;
		if (pulserRunning_) {
			const float period = p.pulSync > 0 ? float(kBeats[p.pulSync] * 60.0 / bpm_) : pulserSeconds(perSlider);
			ramp_ -= 10.0f * dt / std::max(period, 0.001f);
			if (ramp_ <= 0.0f && !(synced && ppqNow >= 0)) {
				ramp_ = 0.0f;
				pulserRunning_ = false;
				pulse = true;
			} else if (ramp_ < 0.0f)
				ramp_ = 0.0f;
		}
		if (synced && ppqNow >= 0 && allowed && !p.pulOff) { // locked to the song position
			const long long div = (long long)std::floor((ppqNow + 1e-6) / double(kBeats[p.pulSync]));
			if (div != lastDivision_) {
				lastDivision_ = div;
				pulse = true;
				startPulser();
			}
		}
		if (oneShot_) {
			oneShot_ = false;
			startPulser();
		}
		if (!p.pulOff) {
			if (p.pulTrig == kPuKeyboard && kbd)
				startPulser();
			if (p.pulTrig == kPuSelf && !(synced && ppqNow >= 0)) {
				if (!allowed)
					selfStarted_ = false;
				else if (!pulserRunning_) {
					if (!selfStarted_) // the first beat sounds as the cycle starts
						pulse = true;
					selfStarted_ = true;
					startPulser();
				}
			}
		}

		bool seqPulse = false;
		if ((p.seqTrig == kTrKeyboard && kbd) || (p.seqTrig == kTrPulser && pulse)) {
			const int n = p.stages + 3;
			seqStage_ = (seqStage_ + 1) % n;
			seqPulse = p.seqPulse[seqStage_] != 0;
		}
		if (seqStage_ >= p.stages + 3)
			seqStage_ = 0;
		if (seqPulse && p.pulTrig == kPuSequencer && !p.pulOff)
			startPulser();
		if ((p.rndTrig == kTrKeyboard && kbd) || (p.rndTrig == kTrPulser && pulse))
			random_.clock();

		// the envelope: linear attack, hold, linear decay; 10 V
		const bool trig = (p.envTrig == kEgKeyboard && kbd) || (p.envTrig == kEgPulser && pulse) ||
		                  (p.envTrig == kEgSequencer && seqPulse);
		const bool gate = p.envTrig == kEgKeyboard && held_ > 0;
		if (trig && p.envMode != kEnvOff) {
			envStage_ = 1;
			envHold_ = 0.0f;
		}
		if (envStage_ == 1) {
			env_ += 10.0f * dt / envSeconds(clampf(p.att + p.attCv * 0.1f * cv[kDAttack], 0.0f, 10.0f));
			if (env_ >= 10.0f) {
				env_ = 10.0f;
				envStage_ = 2;
			}
		} else if (envStage_ == 2) {
			envHold_ += dt;
			const bool done = p.envMode == kEnvSustained && p.envTrig == kEgKeyboard
			                      ? !gate
			                      : envHold_ >= envSeconds(clampf(p.dur + p.durCv * 0.1f * cv[kDDuration], 0.0f, 10.0f));
			if (done)
				envStage_ = 3;
		} else if (envStage_ == 3) {
			env_ -= 10.0f * dt / envSeconds(clampf(p.dec + p.decCv * 0.1f * cv[kDDecay], 0.0f, 10.0f));
			if (env_ <= 0.0f) {
				env_ = 0.0f;
				envStage_ = 0;
			}
		}
		if (p.envMode == kEnvOff) {
			env_ = 0.0f;
			envStage_ = 0;
		}

		// what the voltages do
		const float bend = bend_ * 2.0f / 12.0f;
		pitchOct_ = p.pitch * 0.5f + p.cmpFine / 1200.0f + p.tune / 1200.0f + bend +
		            (p.cmpSign ? -1.0f : 1.0f) * pitchGain(p.pitchCv) * cv[kDPitch] / 1.2f + (p.cmpKbd ? keyV / 1.2f : 0.0f);
		pitchOct_ = clampf(pitchOct_, -4.0f, 8.5f);
		static const float kModScale[6] = {-0.7959f, -0.301f, 0.2041f, 0.699f, 1.2041f, 1.699f}; // log10 of .16 .5 1.6 5 16 50 Hz
		float mOct = p.modFine / 1200.0f + p.tune / 1200.0f + pitchGain(p.frqCv) * cv[kDFreq] / 1.2f +
		             (p.modKbd ? keyV / 1.2f + bend : 0.0f);
		modHz_ = clampf(std::pow(10.0f, scalePoints(kModScale, 6, p.frq * 0.1f)) * std::exp2(mOct), 0.03f, 12000.0f);
		const float idxTarget = clampf(p.idx + p.idxCv * 0.1f * cv[kDIndex], 0.0f, 10.0f);
		idxLag_ += (idxTarget - idxLag_) * (1.0f - std::exp(-dt / (idxTarget > idxLag_ ? 0.008f : 0.05f))); // its vactrol
		const float timTarget = clampf(p.tim + p.timCv * 0.1f * cv[kDTimbre], 0.0f, 10.0f);
		timbre_ += (timTarget - timbre_) * (1.0f - std::exp(-dt / 0.0013f)); // 130k over .01 uF
		levelA_ = clampf(p.g1 + p.g1Cv * 0.1f * cv[kDLevelA], 0.0f, 12.0f);
		levelB_ = clampf(p.g2 + p.g2Cv * 0.1f * cv[kDLevelB], 0.0f, 12.0f);
	}

	void startPulser()
	{
		ramp_ = 10.0f;
		pulserRunning_ = true;
	}

	// Windowed-sinc decimation from the oversampled rate.
	struct Decimator {
		static constexpr int kTaps = 96;
		float h[kTaps] = {0}, z[2 * kTaps] = {0};
		int at = 0, os = 4;
		void prepare(int factor)
		{
			os = factor;
			const float fc = 0.46f / float(factor);
			float sum = 0;
			for (int i = 0; i < kTaps; ++i) {
				const float t = float(i) - 0.5f * float(kTaps - 1);
				const float s = std::sin(2.0f * kPi * fc * t) / (kPi * t);
				const float a = 2.0f * kPi * float(i) / float(kTaps - 1);
				h[i] = s * (0.35875f - 0.48829f * std::cos(a) + 0.14128f * std::cos(2 * a) - 0.01168f * std::cos(3 * a));
				sum += h[i];
			}
			for (float &v : h)
				v /= sum;
		}
		void reset()
		{
			std::memset(z, 0, sizeof z);
			at = 0;
		}
		void push(float x)
		{
			z[at] = z[at + kTaps] = x;
			if (++at == kTaps)
				at = 0;
		}
		float pull() const
		{
			float y = 0;
			for (int i = 0; i < kTaps; ++i)
				y += h[i] * z[at + i];
			return y;
		}
	};

	float sr_ = 44100;
	ComplexOsc osc_;
	ModOsc mod_;
	LowpassGate gate1_, gate2_;
	Spring spring_;
	RandomSource random_;
	Decimator decim_, decimR_;

	// keyboard
	static constexpr int kStack = 16;
	bool keyDown_[128] = {false}, keyHeld_[128] = {false}, sustain_ = false, kbdPulse_ = false;
	uint8_t stack_[kStack] = {0};
	int stackN_ = 0, held_ = 0, note_ = 57;
	float vel_ = 0, at_ = 0, wheel_ = 0, bend_ = 0, porta_ = 0, inv_ = 10, pressure_ = 0;

	// time
	double bpm_ = 120, ppq_ = 0;
	bool playing_ = false, wasPlaying_ = false;
	long long lastDivision_ = -1;
	bool pulserRunning_ = false, selfStarted_ = false, oneShot_ = false;
	float ramp_ = 0, env_ = 0, envHold_ = 0;
	int envStage_ = 0, seqStage_ = 0;

	// the circuits' control values
	float pitchOct_ = 0, modHz_ = 5, idxLag_ = 0, timbre_ = 0, levelA_ = 0, levelB_ = 0, modOut_ = 0, amMod_ = 0, fmDc_ = 0, outK_ = 0.8f, outL_ = 0, outR_ = 0;
	Drift driftC_{0x208u}, driftM_{0x218u};
	float sPitch_ = 0, sWave_ = 0, sA_ = 0, sB_ = 0, sVol_ = 0, sRev_ = 0;
};

} // namespace w208
