// Beta 2 (included inside the plugin class): the touch pad's gestures, numbered plugs, the cords drawn in patch mode as chains of
// small pucks, the panel's three scroll positions and the preset list of SETTINGS. The method and its constants are ModularMPC's (proven on the device). All on the worker thread,
// but for patchParam. A cord is a pin parameter: its value is 1 + which of the source's jacks it is in.

	static constexpr float kDragStart = 12.0f, kEdge = 30.0f, kHitR = 24.0f, kSwipeStart = 60.0f, kSwipeStep = 760.0f;
	static constexpr int kEdgeMs = 600, kHeldMs = 66, kNumPins = kNumPinRows * kNumPinCols;
	static constexpr int kPinBase = kP_pin_period_seq;

	struct Gesture {
		bool active = false, lifted = false, swiping = false;
		float x = 0, y = 0, downX = 0, downY = 0, swipeX = 0; // screen pixels
		int startJack = -1, fixedJack = -1, hover = -1, colour = 5;
		long long edgeSince = 0;
	};

	struct Pt {
		float x, y;
	};

	// host side: the pad, and the buttons (momentary ones reset themselves in the skin)
	// PANEL's Q-Links take the section whose title was last tapped: its controls (lay::kQ), a number beside each, and
	// corners round the section
	void qTick()
	{
		const int asked = qAsked_.exchange(0);
		const int s = asked > 0 && asked <= lay::kSections ? asked - 1 : qSection_;
		const bool moved = s != qSection_;
		const unsigned turned = qTurned_.exchange(0);
		qSection_ = s;
		if (s < 0) // no title tapped yet: the Q-Links are idle and nothing is marked
			return;
		for (int i = 0; i < 16; ++i) {
			const int q = kP_q01 + i, t = lay::kQ[s][i].param;
			if (!moved && (turned & (1u << i))) { // a knob: its target follows; the knob keeps its own travel
				if (t < 0)
					continue;
				values_[size_t(t)]->store(param(t).toNormalised(param(t).toPlain(values_[size_t(q)]->load())));
				qSeen_[i] = values_[size_t(t)]->load();
				tell(t);
				continue;
			}
			const float n = t < 0 ? 0.0f : values_[size_t(t)]->load();
			if (moved) {
				std::string name = t < 0 ? std::string("-") : param(t).name;
				name.resize(std::min<size_t>(name.size(), 15)); // short enough to be kept in place
				const_cast<mpc::Param &>(param(q)).name = name;
			}
			if (moved || n != qSeen_[i]) { // another section, a touch or a preset: the knob takes the value
				qSeen_[i] = n;
				values_[size_t(q)]->store(n);
				tell(q);
			}
		}
		if (moved)
			requestDisplayUpdate();
		showBadges(s);
	}

	void showBadges(int s)
	{
		const float ox = float(lay::kViewX[viewNow()]), w = float(lay::kPageW);
		for (int i = 0; i < 16; ++i) {
			const lay::QCtl &c = lay::kQ[s][i];
			const float x = float(c.x) - ox;
			const bool on = c.param >= 0 && x > 8.0f && x < w - 8.0f;
			if (on) {
				show(kP_qb00x + 2 * i, acrossPuck(x, lay::kBadgeD));
				show(kP_qb00x + 2 * i + 1, upPuck(float(c.y), lay::kBadgeD));
			}
			show(kP_qv00 + i, on ? 1.0f : 0.0f);
		}
		const float a = float(lay::kSectionX[s][0]) - ox, b = float(lay::kSectionX[s][1]) - ox;
		const bool here = b > 30.0f && a < w - 30.0f;
		if (here) {
			const float x0 = std::min(std::max(a + 15.0f, 15.0f), w - 15.0f), x1 = std::min(std::max(b - 15.0f, 15.0f), w - 15.0f);
			const float y0 = float(lay::kHead) + 43.0f, y1 = float(lay::kPageH) - 15.0f;
			for (int n = 0; n < 4; ++n) {
				show(kP_qc0x + 2 * n, acrossPuck(n & 1 ? x1 : x0, 26));
				show(kP_qc0x + 2 * n + 1, upPuck(n & 2 ? y1 : y0, 26));
			}
		}
		show(kP_qcv, here ? 1.0f : 0.0f);
	}

	bool patchParam(int index, float plain)
	{
		if (index < kP_view)
			return false;
		if (index == kP_qfocus) {
			if (plain >= 0.5f)
				qAsked_.store(int(std::lround(plain)));
			return true;
		}
		if (index >= kP_q01 && index < kP_q01 + 16) {
			qTurned_.fetch_or(1u << (index - kP_q01));
			return true;
		}
		if (index == kP_tcx || index == kP_tcy) { // every report is queued: the worker may be busy drawing
			const unsigned head = touchHead_.load(std::memory_order_relaxed);
			ring_[head % kRing] = {get(kP_tcx), get(kP_tcy)};
			touchHead_.store(head + 1, std::memory_order_release);
			return true;
		}
		const bool down = plain >= 0.5f;
		unsigned bit = 0;
		if (index == kP_unpatch) bit = kReqUnpatch;
		else if (index == kP_view_prev) bit = kReqLeft;
		else if (index == kP_view_next) bit = kReqRight;
		else if (index == kP_pr_prev) bit = kReqPagePrev;
		else if (index == kP_pr_next) bit = kReqPageNext;
		else if (index == kP_pr_load) bit = kReqLoad;
		else if (index == kP_pr_save) bit = kReqSave;
		else if (index == kP_pr_ren) bit = kReqRename;
		else if (index == kP_pr_del) bit = kReqDelete;
		if (bit && down)
			requests_.fetch_or(bit);
		return true;
	}

	bool patchText(int index, std::string &out)
	{
		if (index == kP_pr_info || (index >= kP_pr_row0 && index < kP_pr_row0 + lay::kRows)) {
			std::lock_guard<std::mutex> g(listMu_);
			out = index == kP_pr_info ? listInfo_ : listRows_[index - kP_pr_row0];
			return true;
		}
		return false;
	}

	int pinIndex(int d, int s) const { return kPinBase + d * kNumPinCols + s; }
	int pinValue(int d, int s) const { return int(std::lround(get(pinIndex(d, s)))); }
	int viewNow() const { return std::min(std::max(int(std::lround(get(kP_view))), 0), lay::kNumViews - 1); }
	float jackX(int j) const { return float(lay::kJacks[j].x - lay::kViewX[viewNow()]); } // on screen

	int nearestJack(float px, float py, float radius) const
	{
		int best = -1;
		float bd = radius * radius;
		for (int j = 0; j < lay::kNumJacks; ++j) {
			const float dx = jackX(j) - px, dy = float(lay::kJacks[j].y) - py, d = dx * dx + dy * dy;
			if (d <= bd) {
				bd = d;
				best = j;
			}
		}
		return best;
	}

	int jackOf(int dest, int src, int inst) const
	{
		for (int j = 0; j < lay::kNumJacks; ++j) {
			const lay::Jack &k = lay::kJacks[j];
			if (dest >= 0 ? k.dest == dest : (k.src == src && k.inst == inst))
				return j;
		}
		return -1;
	}

	static bool allowed(int a, int b) { return a >= 0 && b >= 0 && (lay::kJacks[a].dest >= 0) != (lay::kJacks[b].dest >= 0); }

	int jackColour(int j) const { return j >= 0 && lay::kJacks[j].src >= 0 ? lay::kSrcColour[lay::kJacks[j].src] : lay::kColours - 1; }

	// a value the screen should have: told only when it differs from what was last told
	void show(int i, float plain)
	{
		const float n = param(i).toNormalised(plain);
		if (told_[size_t(i - kP_view)] == n)
			return;
		told_[size_t(i - kP_view)] = n;
		values_[size_t(i)]->store(n, std::memory_order_relaxed);
		tell(i);
	}

	void setPin(int d, int s, int v)
	{
		const int pair = d * kNumPinCols + s;
		recent_.erase(std::remove(recent_.begin(), recent_.end(), pair), recent_.end());
		if (v > 0)
			recent_.push_back(pair);
		pushValue(pinIndex(d, s), float(v));
	}

	void connect(int a, int b)
	{
		const lay::Jack &d = lay::kJacks[a].dest >= 0 ? lay::kJacks[a] : lay::kJacks[b];
		const lay::Jack &s = lay::kJacks[a].dest >= 0 ? lay::kJacks[b] : lay::kJacks[a];
		setPin(d.dest, s.src, s.inst + 1);
	}

	// the cord into destination j that was plugged in last (the rest of a loaded program: any), as a pair number, or -1
	int cordInto(int j) const
	{
		const int dest = lay::kJacks[j].dest;
		if (dest < 0)
			return -1;
		for (auto it = recent_.rbegin(); it != recent_.rend(); ++it)
			if (*it / kNumPinCols == dest && pinValue(dest, *it % kNumPinCols) > 0)
				return *it;
		for (int s = kNumPinCols - 1; s >= 0; --s)
			if (pinValue(dest, s) > 0)
				return dest * kNumPinCols + s;
		return -1;
	}

	void begin(float px, float py)
	{
		g_ = Gesture{};
		g_.active = true;
		g_.x = g_.downX = px;
		g_.y = g_.downY = py;
		g_.startJack = nearestJack(px, py, kHitR);
	}

	// An output always starts a new cord (bananas stack: one output feeds many inputs). An input with a cord in it gives that cord's
	// plug up, to move or to pull out.
	void lift()
	{
		const int j = g_.startJack;
		const int pair = cordInto(j);
		if (pair >= 0) {
			const int d = pair / kNumPinCols, src = pair % kNumPinCols, v = pinValue(d, src);
			g_.fixedJack = jackOf(-1, src, v - 1);
			g_.colour = cordColour(pair);
			setPin(d, src, 0);
		} else {
			g_.fixedJack = j;
			g_.colour = jackColour(j);
		}
		g_.lifted = true;
		sel_ = -1;
	}

	int patching() const { return int(std::lround(get(kP_patching))); } // 0 both, 1 drag, 2 tap
	bool patchMode() const { return get(kP_cables) >= 0.5f; }

	void dragTo(float px, float py)
	{
		int hover = nearestJack(px, py, kHitR * 1.3f);
		if (hover >= 0 && g_.lifted && !allowed(g_.fixedJack, hover))
			hover = -1;
		g_.hover = hover;
		plugX_ = hover >= 0 ? jackX(hover) : px;
		plugY_ = hover >= 0 ? float(lay::kJacks[hover].y) : py;
		heldDirty_ = true;
	}

	void setView(int v) { pushValue(kP_view, float(std::min(std::max(v, 0), lay::kNumViews - 1))); }

	void edgeTick(long long now) // a plug held at a side: the panel scrolls
	{
		if (!g_.active || !g_.lifted)
			return;
		if (!(g_.hover < 0 && (g_.x < kEdge || g_.x > lay::kPageW - kEdge))) {
			g_.edgeSince = 0;
			return;
		}
		if (!g_.edgeSince)
			g_.edgeSince = now;
		else if (now - g_.edgeSince >= kEdgeMs) {
			g_.edgeSince = now;
			setView(viewNow() + (g_.x < kEdge ? -1 : 1));
			heldDirty_ = true;
		}
	}

	void move(float px, float py)
	{
		g_.x = px;
		g_.y = py;
		const float dx = px - g_.downX, dy = py - g_.downY;
		if (!g_.lifted && patching() != 2 && g_.startJack >= 0 && dx * dx + dy * dy > kDragStart * kDragStart)
			lift();
		if (g_.lifted)
			dragTo(px, py);
		else if (g_.startJack < 0) { // a drag along bare panel: the panel follows the finger
			const bool first = !g_.swiping;
			if (first ? std::fabs(dx) < kSwipeStart || std::fabs(dx) < 1.5f * std::fabs(dy) : std::fabs(px - g_.swipeX) < kSwipeStep)
				return;
			const int by = (first ? dx : px - g_.swipeX) < 0.0f ? 1 : -1;
			g_.swiping = true;
			g_.swipeX = px;
			setView(viewNow() + by);
		}
	}

	void release()
	{
		if (g_.lifted) {
			if (g_.hover >= 0 && allowed(g_.fixedJack, g_.hover))
				connect(g_.fixedJack, g_.hover);
		} else {
			const float dx = g_.x - g_.downX, dy = g_.y - g_.downY;
			const bool still = !g_.swiping && dx * dx + dy * dy <= kDragStart * kDragStart;
			if (still && g_.startJack < 0 && sel_ < 0 && patchMode())
				pushValue(kP_cables, 0.0f); // a tap on bare panel: back to playing
			else if (still && patching() != 1) { // a tap: a jack, then the jack to join it to
				const int j = g_.startJack;
				if (j < 0 || j == sel_)
					sel_ = -1;
				else if (allowed(sel_, j)) {
					connect(sel_, j);
					sel_ = -1;
				} else
					sel_ = j;
			}
		}
		g_ = Gesture{};
		heldDirty_ = true;
	}

	void onTouch(float rx, float ry)
	{
		if (rx == 0.0f && ry == 0.0f) {
			if (g_.active)
				release();
			return;
		}
		if (rx == 0.0f || ry == 0.0f)
			return;
		const float px = rx * float(lay::kPageW), py = float(lay::kHead) + (1.0f - ry) * float(lay::kPageH - lay::kHead);
		if (g_.active) {
			const float dx = px - g_.x, dy = py - g_.y;
			const float jump = g_.startJack < 0 && !g_.lifted ? 600.0f : 220.0f; // (a quick swipe travels further between reports)
			if (dx * dx + dy * dy > jump * jump) {
				release();
				begin(px, py);
			} else
				move(px, py);
		} else
			begin(px, py);
	}

	// a cord's shape: it arches up from the jack row, higher the further it reaches
	static Pt curveAt(Pt a, Pt b, float t)
	{
		const float dist = std::hypot(b.x - a.x, b.y - a.y);
		const Pt c{(a.x + b.x) * 0.5f, std::max(float(lay::kHead) + 8.0f, (a.y + b.y) * 0.5f - std::min(300.0f, 0.22f * dist + 46.0f))};
		const float u = 1.0f - t;
		return {u * u * a.x + 2 * u * t * c.x + t * t * b.x, u * u * a.y + 2 * u * t * c.y + t * t * b.y};
	}

	// Where a puck of diameter d must be told to be for its centre to land on (px, py): the MPC maps 0..1 to the positions that
	// keep the whole picture inside the pad.
	static float acrossPuck(float px, int d) { return std::min(std::max((px - 0.5f * d) / float(lay::kPageW - d), 0.0f), 1.0f); }
	static float upPuck(float py, int d) { return 1.0f - std::min(std::max((py - 0.5f * d) / float(lay::kPageH - d), 0.0f), 1.0f); }

	void puck(int base, int i, float px, float py)
	{
		show(base + 2 * i, acrossPuck(px, lay::kDotD));
		show(base + 2 * i + 1, upPuck(py, lay::kDotD));
	}

	// each cord keeps the lowest free number while it is in
	void numberCords()
	{
		bool used[kNumPins + 1] = {};
		for (int pair = 0; pair < kNumPins; ++pair) {
			if (pinValue(pair / kNumPinCols, pair % kNumPinCols) <= 0)
				number_[pair] = 0;
			used[number_[pair]] = true;
		}
		for (int pair = 0; pair < kNumPins; ++pair)
			if (!number_[pair] && pinValue(pair / kNumPinCols, pair % kNumPinCols) > 0) {
				int n = 1;
				while (used[n])
					++n;
				used[n] = true;
				number_[pair] = n;
			}
	}

	int cordColour(int pair) const
	{
		const int mode = int(std::lround(get(kP_cable_col)));
		if (mode == 1) // in turn
			return (std::max(number_[pair], 1) - 1) % lay::kColours;
		if (mode == 2) // mixed
			return int((unsigned(pair) * 2654435761u >> 11) % unsigned(lay::kColours));
		return lay::kSrcColour[pair % kNumPinCols];
	}

	void layoutTags()
	{
		const float ox = float(lay::kViewX[viewNow()]);
		int stacked[lay::kNumJacks] = {};
		bool seen[lay::kTags] = {};
		for (int pair = 0; pair < kNumPins; ++pair) {
			const int d = pair / kNumPinCols, src = pair % kNumPinCols, v = pinValue(d, src), n = number_[pair] - 1;
			if (v <= 0 || n < 0 || n >= lay::kTags)
				continue;
			const int ends[2] = {jackOf(-1, src, v - 1), jackOf(d, -1, 0)};
			for (int e = 0; e < 2; ++e) {
				const int t = n * 2 + e, j = ends[e];
				const float x = j >= 0 ? float(lay::kJacks[j].x) - ox : -1.0f;
				if (j < 0 || x < 0.0f || x >= float(lay::kPageW)) {
					show(kP_tv00a + t * 3, 0.0f);
					continue;
				}
				const int k = std::min(stacked[j]++, 3); // several cords in one jack: their plugs fan up and right
				show(kP_tg00ax + t * 3, acrossPuck(x + 10.0f * float(k), lay::kTagD));
				show(kP_tg00ax + t * 3 + 1, upPuck(float(lay::kJacks[j].y) - 10.0f * float(k), lay::kTagD));
				show(kP_tv00a + t * 3, float(cordColour(pair) + 1));
			}
			seen[n] = true;
		}
		for (int n = 0; n < lay::kTags; ++n)
			if (!seen[n]) {
				show(kP_tv00a + n * 6, 0.0f);
				show(kP_tv00a + n * 6 + 3, 0.0f);
			}
	}

	void layoutCords()
	{
		const float ox = float(lay::kViewX[viewNow()]);
		const bool full = patchMode();
		for (int col = 0; col < lay::kColours; ++col) {
			std::vector<std::vector<Pt>> runs; // the on-screen parts of this colour's cords, in screen pixels
			float total = 0.0f;
			for (int pair = 0; pair < kNumPins; ++pair) {
				const int d = pair / kNumPinCols, s = pair % kNumPinCols, v = pinValue(d, s);
				if (!full || v <= 0 || cordColour(pair) != col)
					continue;
				const int a = jackOf(-1, s, v - 1), b = jackOf(d, -1, 0);
				if (a < 0 || b < 0)
					continue;
				const Pt pa{float(lay::kJacks[a].x) - ox, float(lay::kJacks[a].y)}, pb{float(lay::kJacks[b].x) - ox, float(lay::kJacks[b].y)};
				std::vector<Pt> run;
				constexpr int steps = 160;
				for (int i = 0; i <= steps; ++i) {
					const Pt p = curveAt(pa, pb, float(i) / steps);
					if (p.x >= 4.0f && p.x <= float(lay::kPageW) - 4.0f) {
						if (!run.empty())
							total += std::hypot(p.x - run.back().x, p.y - run.back().y);
						run.push_back(p);
					} else if (!run.empty()) {
						runs.push_back(run);
						run.clear();
					}
				}
				if (!run.empty())
					runs.push_back(run);
			}
			const float step = std::max(5.5f, total / float(lay::kPool - 2 * int(runs.size()) - 2));
			int used = 0;
			Pt last{0, 0};
			for (const std::vector<Pt> &run : runs) {
				float carry = step; // the first point of a run gets a puck
				for (size_t i = 0; i < run.size() && used < lay::kPool; ++i) {
					if (i)
						carry += std::hypot(run[i].x - run[i - 1].x, run[i].y - run[i - 1].y);
					while (carry >= step && used < lay::kPool) {
						const float back = i ? (carry - step) / std::max(1e-3f, std::hypot(run[i].x - run[i - 1].x, run[i].y - run[i - 1].y)) : 0.0f;
						const float t = std::min(std::max(back, 0.0f), 1.0f);
						last = i ? Pt{run[i].x + (run[i - 1].x - run[i].x) * t, run[i].y + (run[i - 1].y - run[i].y) * t} : run[i];
						wanted_.push_back({col, used++, last});
						carry = i ? carry - step : 0.0f;
					}
				}
			}
			constexpr int per = lay::kPool / lay::kChunks;
			chunks_[col] = (used + per - 1) / per;
			for (int i = used; i < chunks_[col] * per; ++i)
				wanted_.push_back({col, i, last});
			for (int i = chunks_[col]; i < lay::kChunks; ++i)
				show(kP_pv0_0 + col * lay::kChunks + i, 0.0f);
		}
	}

	void pump() // a few pucks per pass, so that the pad is still read while a screenful moves
	{
		for (int n = 0; n < 8 && wantedAt_ < wanted_.size(); ++n, ++wantedAt_) {
			const Want &w = wanted_[wantedAt_];
			puck(kP_pb0_000x, w.colour * lay::kPool + w.i, w.at.x, w.at.y);
		}
		if (wantedAt_ >= wanted_.size() && !shownChunks_) {
			for (int col = 0; col < lay::kColours; ++col)
				for (int i = 0; i < chunks_[col]; ++i)
					show(kP_pv0_0 + col * lay::kChunks + i, 1.0f);
			shownChunks_ = true;
		}
	}

	void updateHeld()
	{
		int col = -1, plug = -1;
		Pt at{0, 0};
		if (g_.lifted && g_.fixedJack >= 0) {
			col = plug = g_.colour;
			const Pt a{std::min(std::max(jackX(g_.fixedJack), 6.0f), float(lay::kPageW) - 6.0f), float(lay::kJacks[g_.fixedJack].y)};
			at = {plugX_, plugY_};
			for (int i = 0; i < lay::kHeld; ++i) {
				const Pt p = curveAt(a, at, float(i) / float(lay::kHeld - 1));
				puck(kP_hb0_00x, col * lay::kHeld + i, p.x, p.y);
			}
		} else if (sel_ >= 0 && jackX(sel_) >= 0.0f && jackX(sel_) <= float(lay::kPageW)) { // a tapped jack: a plug waits on it
			plug = jackColour(sel_);
			at = {jackX(sel_), float(lay::kJacks[sel_].y)};
		}
		if (plug >= 0) {
			show(kP_drag_x, acrossPuck(at.x, lay::kPlugD));
			show(kP_drag_y, upPuck(at.y, lay::kPlugD));
		}
		show(kP_drag_col, float(plug + 1));
		for (int c = 0; c < lay::kColours; ++c)
			show(kP_hv0 + c, c == col ? 1.0f : 0.0f);
		// while a cord is being made: dashed rings on the jacks that can take its other end, a ring under the finger's jack, and
		// the sides that scroll the panel
		const int from = g_.lifted ? g_.fixedJack : sel_;
		const int ring = from < 0 ? 0 : 1 + (g_.lifted ? g_.colour : jackColour(from));
		int used = 0;
		for (int j = 0; ring && j < lay::kNumJacks && used < lay::kRings; ++j) {
			if (!allowed(from, j) || jackX(j) < 0.0f || jackX(j) > float(lay::kPageW))
				continue;
			show(kP_rg00x + 2 * used, acrossPuck(jackX(j), lay::kRingD));
			show(kP_rg00x + 2 * used + 1, upPuck(float(lay::kJacks[j].y), lay::kRingD));
			show(kP_rv00 + used, float(ring));
			++used;
		}
		for (; used < lay::kRings; ++used)
			show(kP_rv00 + used, 0.0f);
		const bool over = g_.lifted && g_.hover >= 0;
		if (over) { // the hover ring is a larger picture, placed by the same two values as the plug
			show(kP_drag_x, acrossPuck(plugX_, lay::kPlugD));
			show(kP_drag_y, upPuck(plugY_, lay::kPlugD));
		}
		show(kP_hover, over ? 1.0f : 0.0f);
		show(kP_edge_l, g_.lifted && viewNow() > 0 ? 1.0f : 0.0f);
		show(kP_edge_r, g_.lifted && viewNow() < lay::kNumViews - 1 ? 1.0f : 0.0f);
	}

	// ---- the preset list of SETTINGS ------------------------------------------------------------------------------------
	int listBank() const { return int(std::lround(get(kP_pr_bank))); } // 0 user, 1 factory
	std::vector<int> listPrograms()                                     // the program numbers in the bank shown
	{
		std::vector<int> v;
		if (listBank() == 1)
			for (int i = 0; i < kNumFactory; ++i)
				v.push_back(i);
		else {
			std::lock_guard<std::mutex> g(favMu_);
			for (int i = 0; i < kFavSlots; ++i)
				if (favs_[size_t(i)].used)
					v.push_back(kNumFactory + i);
		}
		return v;
	}

	std::string programName(int p)
	{
		if (p == 0)
			return "Init";
		if (p < kNumFactory)
			return kFactoryPresets[p - 1].name;
		std::lock_guard<std::mutex> g(favMu_);
		return favs_[size_t(p - kNumFactory)].name;
	}

	void showList()
	{
		const std::vector<int> v = listPrograms();
		const int pages = std::max(1, (int(v.size()) + lay::kRows - 1) / lay::kRows);
		page_ = std::min(std::max(page_, 0), pages - 1);
		std::string rows[lay::kRows];
		for (int r = 0; r < lay::kRows; ++r) {
			const int i = page_ * lay::kRows + r;
			if (i < int(v.size()))
				rows[r] = programName(v[size_t(i)]);
		}
		char info[64];
		std::snprintf(info, sizeof info, "%d %s    page %d of %d", int(v.size()), listBank() ? "factory" : "saved", page_ + 1, pages);
		if (v.empty())
			rows[0] = "Nothing saved yet";
		{
			std::lock_guard<std::mutex> g(listMu_);
			listInfo_ = info;
			for (int r = 0; r < lay::kRows; ++r)
				listRows_[r] = rows[r];
		}
		// the host reads a row again when its value changes: a value made from the words, so that the same list always has
		// the same one (a state saved and loaded keeps it)
		std::string words = info;
		for (int r = 0; r < lay::kRows; ++r)
			words += "\n" + rows[r];
		const float stamp = float(1 + std::hash<std::string>{}(words) % 1023);
		for (int r = -1; r < lay::kRows; ++r) {
			if (stateAt_.load() != seenState_) // a state loaded meanwhile: its values stand until the list is made again
				return;
			pushValue(r < 0 ? kP_pr_info : kP_pr_row0 + r, stamp);
		}
		wantDisplay_.store(true);
	}

	int pickedProgram() // the selected row's program, or -1
	{
		const int row = int(std::lround(get(kP_pr_sel))) - 1;
		const std::vector<int> v = listPrograms();
		const int i = page_ * lay::kRows + row;
		return row >= 0 && i < int(v.size()) ? v[size_t(i)] : -1;
	}

	void openKeyboard(const std::string &name, const std::vector<float> &vals, const std::string &renaming)
	{
		{
			std::lock_guard<std::mutex> g(favMu_);
			kbValues_ = vals;
			kbName_ = name.substr(0, size_t(kFavNameMax));
			kbRename_ = renaming;
			kbShift_ = false;
		}
		kbOpen_.store(true);
		kbDirty_.store(true);
	}

	void listRequests(unsigned req)
	{
		if (req & (kReqPagePrev | kReqPageNext)) {
			page_ += (req & kReqPageNext) ? 1 : -1;
			pushValue(kP_pr_sel, 0.0f);
			listDirty_ = true;
		}
		const int p = pickedProgram();
		if ((req & kReqLoad) && p >= 0) {
			std::vector<float> vals;
			if (p == 0)
				vals = defaults_;
			else if (p < kNumFactory)
				vals = factory_[size_t(p - 1)];
			else {
				std::lock_guard<std::mutex> g(favMu_);
				vals = favs_[size_t(p - kNumFactory)].values;
			}
			currentProgram_ = p;
			applyValues(vals);
		}
		if (req & kReqSave) {
			std::vector<float> vals;
			for (int i = 0; i < kNumParams; ++i)
				vals.push_back(get(i));
			openKeyboard(currentName(), vals, "");
		}
		if ((req & (kReqRename | kReqDelete)) && p >= kNumFactory) { // the factory programs stay as they are
			Fav f;
			{
				std::lock_guard<std::mutex> g(favMu_);
				f = favs_[size_t(p - kNumFactory)];
			}
			if (req & kReqRename)
				openKeyboard(f.name, f.values, f.path);
			else {
				{
					std::lock_guard<std::mutex> g(favMu_);
					xplDelete_.push_back(f.path);
				}
				favDirty_.store(true);
				pushValue(kP_pr_sel, 0.0f);
			}
		}
	}

	void patchTick(long long now)
	{
		const unsigned head = touchHead_.load(std::memory_order_acquire);
		if (head - touchTail_ > kRing)
			touchTail_ = head - kRing;
		for (; touchTail_ != head; ++touchTail_)
			onTouch(ring_[touchTail_ % kRing].x, ring_[touchTail_ % kRing].y);
		edgeTick(now);
		const unsigned req = requests_.exchange(0);
		if (req & kReqUnpatch) {
			for (int d = 0; d < kNumPinRows; ++d)
				for (int s = 0; s < kNumPinCols; ++s)
					if (pinValue(d, s) > 0)
						setPin(d, s, 0);
			sel_ = -1;
			heldDirty_ = true;
		}
		if (req & (kReqLeft | kReqRight))
			setView(viewNow() + ((req & kReqRight) ? 1 : -1));
		const long long state = stateAt_.load();
		if (state != seenState_) { // a project loaded: the screen has the saved pucks, not what was last told
			if (now - state < 700)
				return;
			seenState_ = state;
			std::fill(told_.begin(), told_.end(), -1.0f);
			signature_ = 0;
			g_ = Gesture{};
			sel_ = -1;
			heldDirty_ = listDirty_ = true;
		}
		listRequests(req);
		uint64_t list = uint64_t(listBank()) + 2;
		{
			std::lock_guard<std::mutex> g(favMu_);
			for (const Fav &f : favs_)
				list = (list ^ std::hash<std::string>{}(f.used ? f.name : std::string())) * 1099511628211ull;
		}
		if (list != listSig_) {
			if (listBank() != seenBank_) {
				seenBank_ = listBank();
				page_ = 0;
				pushValue(kP_pr_sel, 0.0f);
			}
			listSig_ = list;
			listDirty_ = true;
		}
		if (listDirty_ && now - stateAt_.load() > 500) {
			listDirty_ = false;
			showList();
		}
		uint64_t sig = 1469598103934665603ull ^ uint64_t(viewNow() + 1 + 4 * patchMode() + 8 * std::lround(get(kP_cable_col)));
		for (int i = 0; i < kNumPins; ++i)
			sig = (sig ^ uint64_t(std::lround(get(kPinBase + i)))) * 1099511628211ull;
		if (sig != signature_) {
			signature_ = sig;
			wanted_.clear();
			wantedAt_ = 0;
			shownChunks_ = false;
			numberCords();
			layoutTags();
			layoutCords();
			heldDirty_ = true;
		}
		qTick();
		show(kP_pview, patchMode() || g_.lifted || sel_ >= 0 ? 1.0f : 0.0f);
		if (heldDirty_ && now - lastHeld_ >= kHeldMs) {
			heldDirty_ = false;
			lastHeld_ = now;
			updateHeld();
		}
		pump();
	}

	struct Want {
		int colour, i;
		Pt at;
	};
	Gesture g_;
	static constexpr unsigned kRing = 256;
	std::atomic<unsigned> touchHead_{0};
	unsigned touchTail_ = 0;
	Pt ring_[kRing] = {};
	enum : unsigned {
		kReqUnpatch = 1, kReqLeft = 2, kReqRight = 4, kReqPagePrev = 8, kReqPageNext = 16, kReqLoad = 32, kReqSave = 64, kReqRename = 128,
		kReqDelete = 256
	};
	std::atomic<unsigned> requests_{0};
	std::mutex listMu_;
	std::string listInfo_, listRows_[lay::kRows];
	uint64_t listSig_ = 0;
	int page_ = 0, seenBank_ = 0;
	bool listDirty_ = true;
	int number_[kNumPins] = {};
	long long seenState_ = 0, lastHeld_ = 0;
	uint64_t signature_ = 0;
	int sel_ = -1, chunks_[lay::kColours] = {};
	float plugX_ = 0, plugY_ = 0;
	bool heldDirty_ = true, shownChunks_ = false;
	std::atomic<unsigned> qTurned_{0};
	std::atomic<int> qAsked_{0};
	int qSection_ = -1;
	float qSeen_[16] = {};
	std::vector<int> recent_;
	std::vector<Want> wanted_;
	size_t wantedAt_ = 0;
	std::vector<float> told_ = std::vector<float>(size_t(kNumParams - kP_view), -1.0f);
