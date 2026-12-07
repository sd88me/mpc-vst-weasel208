// The parameters (plain values, by ParamIndex) as the engine's panel settings.
#pragma once
#include <cmath>

#include "m208/engine.h"
#include "params_gen.h"

namespace w208 {

template <class Get> Patch toPatch(Get get)
{
	Patch p;
	auto n = [&get](int i) { return int(std::lround(get(i))); };
	p.volume = get(kP_volume);
	p.chanA = get(kP_chan_a);
	p.chanB = get(kP_chan_b);
	p.reverb = get(kP_reverb);
	p.stereo = n(kP_stereo);
	p.modKbd = n(kP_mod_kbd) == 0;
	p.modWave = n(kP_mod_wave);
	p.modMode = n(kP_mod_mode);
	p.modFine = get(kP_mod_fine);
	p.idxCv = get(kP_idx_cv);
	p.idx = get(kP_idx);
	p.frqCv = get(kP_frq_cv);
	p.frq = get(kP_frq);
	p.cmpKbd = n(kP_cmp_kbd) == 0;
	p.cmpSign = n(kP_cmp_sign);
	p.cmpFine = get(kP_cmp_fine);
	p.pitchCv = get(kP_pitch_cv);
	p.pitch = get(kP_pitch);
	p.waveshape = get(kP_waveshape);
	p.waveSel = n(kP_wave_sel);
	p.timCv = get(kP_tim_cv);
	p.tim = get(kP_tim);
	p.routing = n(kP_routing);
	p.g1Mode = n(kP_g1_mode);
	p.g2Mode = n(kP_g2_mode);
	p.g1Cv = get(kP_g1_cv);
	p.g1 = get(kP_g1);
	p.g2Cv = get(kP_g2_cv);
	p.g2 = get(kP_g2);
	p.envTrig = n(kP_env_trig);
	p.envMode = n(kP_env_mode);
	p.att = get(kP_att);
	p.dur = get(kP_dur);
	p.dec = get(kP_dec);
	p.attCv = get(kP_att_cv);
	p.durCv = get(kP_dur_cv);
	p.decCv = get(kP_dec_cv);
	p.pulTrig = n(kP_pul_trig);
	p.pulOff = n(kP_pul_mode);
	p.pulSync = n(kP_pul_sync);
	p.perCv = get(kP_per_cv);
	p.per = get(kP_per);
	p.seqTrig = n(kP_seq_trig);
	p.stages = n(kP_stages);
	for (int i = 0; i < 5; ++i) {
		p.seqPulse[i] = n(kP_seq_p1 + i);
		p.seqV[i] = get(kP_seq_v1 + i);
	}
	p.rndTrig = n(kP_rnd_trig);
	p.porta = get(kP_porta);
	p.shift = n(kP_shift);
	p.presetSel = n(kP_preset_sel);
	for (int i = 0; i < 3; ++i)
		p.presetV[i] = get(kP_preset_v1 + i);
	p.pressureFrom = n(kP_pressure_from);
	p.run = n(kP_run);
	p.tune = get(kP_tune);
	for (int r = 0; r < kNumPinRows; ++r) {
		uint16_t m = 0;
		for (int c = 0; c < kNumPinCols; ++c)
			if (get(kP_pin_period_seq + r * kNumPinCols + c) >= 0.5f)
				m |= uint16_t(1u << c);
		p.pins[r] = m;
	}
	return p;
}

} // namespace w208
