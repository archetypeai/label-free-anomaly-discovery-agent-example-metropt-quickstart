/**
 * Builds the LFA card's model: the air production unit of a Metro do Porto train, the machine the
 * MetroPT-3 dataset records. A motor drives a screw compressor on a skid, its cooler fan on the
 * housing's face; the compressed air goes to the oil separator, through the twin towers of the air
 * dryer and down into the main reservoir, then out to the train's pneumatic panel. The seven
 * analog channels this example reads sit on the parts they measure:
 *
 *   Motor_current    on the motor's terminal box;
 *   TP2              the gauge on the oil separator, the pressure at the compressor;
 *   Oil_temperature  on the oil separator's side;
 *   H1, DV_pressure  the separator's drain and the dryer towers' manifold;
 *   Reservoirs, TP3  the gauge on the reservoir, the pressure on the way to the panel.
 *
 * The cycle plays what the agent finds without labels. RUNNING: the motor turns, the fan spins
 * and air runs through the pipes. LEAK: a flange on the dryer's outlet hisses (puffs in the
 * console's critical token, the one coloured mark in the model) and the reservoir's needle sags
 * while the compressor runs on. Then the needle recovers. The machine keeps running throughout,
 * so the card never looks stalled.
 *
 *   node scripts/card-model/lfa-compressor.mjs --out <svg>                  writes the SVG (the console keeps it as
 *                                                                     src/lib/components/agents/models/lfa-compressor.svg)
 *   node scripts/card-model/lfa-compressor.mjs --out <svg> --preview <html>  also a standalone page; ?t=<s> pauses it there
 *
 * World units are decimetres, roughly: z up, the drive line along x with the reservoir toward +x,
 * the viewer toward +x and +y.
 */
import process from 'node:process';
import {
	key,
	keyed as keyedAt,
	outArg,
	previewArg,
	turning as turningAt,
	writeModel,
	ZERO
} from './common.mjs';
import * as k from './kit/iso-kit.mjs';
import * as G from './kit/lathe.mjs';
import { tubePieces, tubeSvg } from './kit/tube.mjs';

const svgAt = outArg(process.argv.slice(2));
const previewAt = previewArg(process.argv.slice(2));

const WIDTH = 560;
const HEIGHT = 340;

// --- layout ------------------------------------------------------------------------------
const FLOOR = { x: -23.5, y: -8, w: 43, d: 15.5, r: 0 };
const FLOOR_T = 1.2;
const SKID = { x: -22.5, y: -6.5, w: 41, d: 10, r: 0 };
const SKID_H = 1.2;
const BASE_TOP = SKID_H;
// The drive line: motor, coupling, into the compressor housing.
const AXIS_Y = -1.5;
const AXIS_Z = BASE_TOP + 4.6;
const MOTOR = { x0: -21.5, x1: -12.5, r: 3.4 };
const TBOX = { x: -18.6, y: AXIS_Y - 1.8, w: 3.6, d: 3.6, r: 0.3 };
const TBOX_Z = AXIS_Z + MOTOR.r - 0.4;
const TBOX_H = 2.2;
const COUPLING = { x0: -11.9, x1: -10.1, r: 1.4 };
const SHAFT_R = 0.55;
// The screw compressor's housing, its cooler fan on the face toward +y and the intake filter on top.
const HOUSING = { x: -9.5, y: -5.5, w: 8, d: 7.5, r: 0.6 };
const HOUSING_H = 8.6;
const HOUSING_TOP = BASE_TOP + HOUSING_H;
const FAN = { x: -5.5, z: BASE_TOP + 4.4, r: 2.9 };
const FILTER = { x: -7.4, y: -3.4, r: 1.4, h: 2.2 };
// The oil separator, standing at the housing's +x side.
const LINE_Y = -3;
const SEP = { x: 2.6, r: 2.4, h: 8.4 };
const SEP_TOP = BASE_TOP + SEP.h + 1.9;
// The air dryer: two towers on a common manifold.
const TOWERS = [7.4, 10.6];
const TOWER_R = 1.35;
const MANIFOLD = { x: 5.6, y: LINE_Y - 1.6, w: 6.8, d: 3.2, r: 0.3 };
const MANIFOLD_H = 1.4;
const TOWER_Z = BASE_TOP + MANIFOLD_H;
const TOWER_H = 8.6;
const TOWER_TOP = TOWER_Z + TOWER_H + 1.2;
// The main reservoir, lying along y at the +x end of the skid, on two saddles.
const RES = { x: 15.6, y0: -5.2, y1: 3.8, r: 2.6 };
const RES_Z = BASE_TOP + 1.3 + RES.r;
// The pipes' highest run, and the flange that leaks on the dryer's outlet.
const HEADER_Z = TOWER_TOP + 2;
const PIPE_R = 0.75;
const LEAK_Z = RES_Z + RES.r + 3.2;
// The outlet from the reservoir's near end toward the pneumatic panel, off the floor's edge.
const OUT_END = FLOOR.y + FLOOR.d + 1;

// --- the cycle, in seconds ----------------------------------------------------------------
const PERIOD = 12;
const T = {
	leak: [5.6, 10],
	recover: [10, 11.2]
};
// The motor, the fan and the air run through the whole cycle, the leak included.
const RUNNING = [[0, PERIOD]];

// --- camera -------------------------------------------------------------------------------
const P = k.fitProjection(
	[
		...k.boxCorners(FLOOR, -FLOOR_T, 0),
		[-3, LINE_Y, HEADER_Z + 1],
		[RES.x, LINE_Y, HEADER_Z + 1],
		[RES.x, OUT_END, RES_Z],
		[MOTOR.x0, AXIS_Y, TBOX_Z + TBOX_H]
	],
	WIDTH,
	HEIGHT,
	{ pad: 4, azimuth: 36 }
);
const at = (p) => k.iso(p, P);
const S = (paths, style) => k.solidSvg(paths, style);
const L = (d, style) => k.lineSvg(d, style);
const seg = (a, b) => k.segment(a, b, P);
const origin = at([0, 0, 0]);
const screenOf = ([x, y, z]) => {
	const p = at([x, y, z]);
	return [+(p[0] - origin[0]).toFixed(2), +(p[1] - origin[1]).toFixed(2)];
};
const alongX = (x) => G.frameOf([x, AXIS_Y, AXIS_Z], [1, 0, 0], [0, 1, 0], [0, 0, 1]);
const alongZ = (x, y, z) => G.frameOf([x, y, z], [0, 0, 1], [1, 0, 0], [0, 1, 0]);
const alongY = (x, y, z) => G.frameOf([x, y, z], [0, 1, 0], [1, 0, 0], [0, 0, 1]);
// A keyed group starts drawn at its pose for t = 0, so the still (before the first frame, or under
// reduced motion) shows the opening of the cycle: the machine at rest, no leak.
const keyed = (keys, svg) => keyedAt(PERIOD, keys, svg);
const turning = (spans, frames, fps, order) => turningAt(PERIOD, spans, frames, fps, order);
const box = (x, y, w, d) => ({ x, y, w, d, r: 0 });
const tube = (route, r, tone, caps = [false, false]) =>
	tubePieces(route, r, P, { maxLength: 400, caps, spacing: 0.4 })
		.map((piece) => tubeSvg(piece, { tone }))
		.join('');
const TURN_FRAMES = 6;

// --- the floor and the skid -----------------------------------------------------------------
function ground() {
	const out = [S(k.slabOf(FLOOR, -FLOOR_T, FLOOR_T, P, 1), { tone: 'hi' })];
	out.push(S(k.slabOf(SKID, 0, SKID_H, P, 1), { tone: 'hi' }));
	// Mounting bolts along the skid's long edges.
	const bolts = [];
	for (const x of [-20.5, -13, -4, 5, 13.5])
		for (const y of [SKID.y + 0.7, SKID.y + SKID.d - 0.7])
			bolts.push(k.ring(x, y, 0.3, BASE_TOP, P, 12));
	out.push(L(bolts.join(''), { tone: 'lo' }));
	return out.join('');
}

// --- the motor ------------------------------------------------------------------------------
function motor() {
	const F = alongX(MOTOR.x0);
	const len = MOTOR.x1 - MOTOR.x0;
	const out = [];
	for (const x of [MOTOR.x0 + 1.4, MOTOR.x1 - 2.8])
		out.push(
			S(k.slabOf(box(x, AXIS_Y - 3, 1.4, 6), BASE_TOP, AXIS_Z - 2 - BASE_TOP, P, 1), {
				tone: 'hi'
			})
		);
	// The fan cowl, the finned frame and the drive-end shield.
	out.push(S(G.disc(-1.2, 0, MOTOR.r - 0.4, F, P), { tone: 'hi' }));
	out.push(S(G.disc(0, len - 0.7, MOTOR.r, F, P), { tone: 'hi' }));
	out.push(
		k.fadedSvg(G.ribsOf(F, 0.4, len - 1.1, MOTOR.r, 26, P, { fade: [0.05, 0.5] }), { tone: 'lo' })
	);
	out.push(S(G.disc(len - 0.7, len, MOTOR.r - 0.5, F, P), { tone: 'hi' }));
	// The terminal box, where the current is read.
	out.push(S(k.slabOf(TBOX, TBOX_Z, TBOX_H, P, 2), { tone: 'hi' }));
	return out.join('');
}

// --- the shaft and the coupling -------------------------------------------------------------
function shaft() {
	return S(G.disc(0, HOUSING.x - MOTOR.x1 + 0.2, SHAFT_R, alongX(MOTOR.x1), P), { tone: 'mid' });
}
function coupling() {
	const F = alongX(COUPLING.x0);
	const len = COUPLING.x1 - COUPLING.x0;
	const ribs = (phase) =>
		k.fadedSvg(G.ribsOf(F, 0.1, len - 0.1, COUPLING.r, 8, P, { fade: [0.05, 0.45], phase }), {
			tone: 'lo'
		});
	const step = (2 * Math.PI) / 8 / TURN_FRAMES;
	return (
		S(G.disc(0, len, COUPLING.r, F, P), { tone: 'hi' }) +
		L(G.arcOf(F, len / 2, COUPLING.r, P), { tone: 'mid' }) +
		turning(
			RUNNING,
			Array.from({ length: TURN_FRAMES }, (_, i) => ribs(i * step))
		)
	);
}

// --- the compressor housing, its cooler fan and intake filter -------------------------------
function housing() {
	const out = [S(k.slabOf(HOUSING, BASE_TOP, HOUSING_H, P, 4), { tone: 'hi' })];
	// A seam round the housing where the air end meets the cooler.
	out.push(L(k.sideSeam(HOUSING, BASE_TOP + HOUSING_H - 2.2, P, 4), { tone: 'lo' }));
	// The intake filter canister and its cap.
	const { x, y, r, h } = FILTER;
	out.push(S(k.cylinder(x, y, r, HOUSING_TOP, h, P, 32), { tone: 'hi' }));
	out.push(S(k.cylinder(x, y, r + 0.3, HOUSING_TOP + h, 0.5, P, 32), { tone: 'hi' }));
	return out.join('');
}
function fan() {
	const fy = HOUSING.y + HOUSING.d;
	const F = alongY(FAN.x, fy, FAN.z);
	const out = [S(G.ringBand(0, 0.35, FAN.r - 0.4, FAN.r, F, P), { tone: 'hi' })];
	out.push(L(G.circleOf(F, 0.05, FAN.r - 0.4, P), { tone: 'lo' }));
	const BLADES = 5;
	const blades = (phase) =>
		L(G.spokesOf(F, 0.12, 0.5, FAN.r - 0.6, BLADES, P, { phase, sweep: 0.5 }), { tone: 'mid' });
	const step = (2 * Math.PI) / BLADES / TURN_FRAMES;
	out.push(
		turning(
			RUNNING,
			Array.from({ length: TURN_FRAMES }, (_, i) => blades(i * step))
		)
	);
	out.push(S(G.disc(0, 0.3, 0.5, F, P), { tone: 'hi' }));
	// The guard's cross wires, standing still over the blades.
	out.push(L(G.spokesOf(F, 0.3, 0.5, FAN.r - 0.4, 4, P, { phase: Math.PI / 4 }), { tone: 'lo' }));
	return out.join('');
}

// --- the oil separator --------------------------------------------------------------------------
function separator() {
	const { x, r, h } = SEP;
	const F = alongZ(x, LINE_Y, BASE_TOP);
	const out = [
		S(
			G.solidOf(
				[
					[0, r],
					[h, r],
					[h + 0.9, r * 0.88],
					[h + 1.5, r * 0.62],
					[h + 1.9, r * 0.3]
				],
				F,
				P
			),
			{ tone: 'hi' }
		)
	];
	// Its girth weld and the drain valve low on the near side (H1, the separator's purge).
	out.push(L(G.arcOf(F, h * 0.55, r, P), { tone: 'lo' }));
	const drain = alongY(x + 0.8, LINE_Y + r - 0.3, BASE_TOP + 1.2);
	out.push(S(G.disc(0, 0.9, 0.35, drain, P), { tone: 'mid' }));
	// The oil temperature sensor, a puck on the near side.
	const puck = alongY(x - 0.6, LINE_Y + r - 0.1, BASE_TOP + 4.2);
	out.push(S(G.disc(0, 0.6, 0.55, puck, P), { tone: 'hi' }));
	return out.join('');
}

// --- the air dryer ------------------------------------------------------------------------------
function dryer() {
	const out = [S(k.slabOf(MANIFOLD, BASE_TOP, MANIFOLD_H, P, 2), { tone: 'hi' })];
	for (const x of TOWERS) {
		const F = alongZ(x, LINE_Y, TOWER_Z);
		out.push(
			S(
				G.solidOf(
					[
						[0, TOWER_R],
						[TOWER_H, TOWER_R],
						[TOWER_H + 0.7, TOWER_R * 0.8],
						[TOWER_H + 1.2, TOWER_R * 0.35]
					],
					F,
					P
				),
				{ tone: 'hi' }
			)
		);
		out.push(
			L(G.arcOf(F, 0.8, TOWER_R, P) + G.arcOf(F, TOWER_H - 0.8, TOWER_R, P), { tone: 'lo' })
		);
	}
	// The purge silencer on the manifold's near face (DV_pressure reads the towers' discharge).
	const sil = alongY(TOWERS[0] + 1.6, MANIFOLD.y + MANIFOLD.d, BASE_TOP + MANIFOLD_H / 2);
	out.push(S(G.disc(0, 0.8, 0.45, sil, P), { tone: 'mid' }));
	return out.join('');
}

// --- the reservoir ------------------------------------------------------------------------------
function reservoir() {
	const out = [];
	for (const y of [RES.y0 + 1.6, RES.y1 - 1.6])
		out.push(S(k.slabOf(box(RES.x - 1.6, y - 0.5, 3.2, 1), BASE_TOP, 1.6, P, 1), { tone: 'hi' }));
	const F = alongY(RES.x, RES.y0, RES_Z);
	const len = RES.y1 - RES.y0;
	out.push(
		S(
			G.solidOf(
				[
					[-1, RES.r * 0.4],
					[-0.6, RES.r * 0.85],
					[0, RES.r],
					[len, RES.r],
					[len + 0.6, RES.r * 0.85],
					[len + 1, RES.r * 0.4]
				],
				F,
				P
			),
			{ tone: 'hi' }
		)
	);
	out.push(L(G.arcOf(F, 0, RES.r, P) + G.arcOf(F, len, RES.r, P), { tone: 'lo' }));
	return out.join('');
}

// --- the pipes -----------------------------------------------------------------------------------
// Compressor to separator: up off the housing, over, and down into the separator's dome.
const DISCHARGE_ROUTE = [
	[-3, LINE_Y, HOUSING_TOP],
	[-3, LINE_Y, HEADER_Z - 1],
	[SEP.x, LINE_Y, HEADER_Z - 1],
	[SEP.x, LINE_Y, SEP_TOP - 0.3]
];
// Separator to the first tower, a short run between their sides.
const CROSS_ROUTE = [
	[SEP.x + SEP.r - 0.2, LINE_Y, BASE_TOP + SEP.h - 1],
	[TOWERS[0] - TOWER_R + 0.2, LINE_Y, BASE_TOP + SEP.h - 1]
];
// Dried air off the second tower's top, over, and down into the reservoir: the flange on the drop
// is the one that leaks.
const DRY_ROUTE = [
	[TOWERS[1], LINE_Y, TOWER_TOP - 0.3],
	[TOWERS[1], LINE_Y, HEADER_Z],
	[RES.x, LINE_Y, HEADER_Z],
	[RES.x, LINE_Y, RES_Z + RES.r - 0.3]
];
// The reservoir's near end out to the pneumatic panel, off the floor.
const OUT_ROUTE = [
	[RES.x, RES.y1 + 0.8, RES_Z],
	[RES.x, OUT_END, RES_Z]
];
function pipes() {
	return (
		tube(G.fillet(DISCHARGE_ROUTE, 2.4, 16, { P, tube: PIPE_R }), PIPE_R, 'hi') +
		tube(CROSS_ROUTE, PIPE_R, 'hi')
	);
}
function dryLine() {
	const out = [tube(G.fillet(DRY_ROUTE, 2.4, 16, { P, tube: PIPE_R }), PIPE_R, 'hi')];
	// The flange on the drop: two plates and their bolt ring.
	const F = alongZ(RES.x, LINE_Y, LEAK_Z);
	out.push(S(G.disc(-0.35, 0.35, PIPE_R + 0.6, F, P), { tone: 'hi' }));
	out.push(L(G.arcOf(F, 0, PIPE_R + 0.6, P), { tone: 'mid' }));
	return out.join('');
}
function outlet() {
	return tube(OUT_ROUTE, PIPE_R, 'hi', [false, true]);
}

// --- the air: dots running along the pipes while the compressor runs ---------------------------
function flow(route, radius, n, life) {
	const V = G.viewOf(P);
	const lengths = route.slice(1).map((p, i) => G.len3(G.sub3(p, route[i])));
	const total = lengths.reduce((a, b) => a + b, 0);
	const start = screenOf(route[0]);
	const stops = [];
	let run = 0;
	for (let i = 1; i < route.length; i++) {
		run += lengths[i - 1];
		const p = screenOf(route[i]);
		stops.push([
			(run / total) * life,
			[+(p[0] - start[0]).toFixed(2), +(p[1] - start[1]).toFixed(2)]
		]);
	}
	const [, end] = stops[stops.length - 1];
	const out = [];
	for (let i = 0; i < n; i++) {
		const keys = [key(0, ZERO, 0)];
		for (const [a, b] of RUNNING) {
			for (let t0 = a + (i * life) / n; t0 + life <= b; t0 += life) {
				keys.push(key(t0, ZERO, 0), key(t0 + 0.1, ZERO, 1));
				for (const [dt, off] of stops.slice(0, -1)) keys.push(key(t0 + dt, off, 1));
				keys.push(key(t0 + life - 0.1, end, 1), key(t0 + life, end, 0), key(t0 + life, ZERO, 0));
			}
		}
		keys.push(key(PERIOD, ZERO, 0));
		const p = G.add3(route[0], G.mul3(V, radius));
		out.push(keyed(keys, k.dotsSvg([at(p)], { size: 1.2, tone: 'hi' })));
	}
	return out.join('');
}

// --- the gauges ----------------------------------------------------------------------------------
// A dial on a short stem, its face toward +y; the needle sweeps from LOW (left) to HIGH (right).
const DIAL_R = 1.1;
const HIGH = 0.45;
const LOW = 2.1;
// The dials turn to face the viewer, so they read as round faces rather than edge-on.
const FACING = (() => {
	const V = G.viewOf(P);
	return G.unit3([V[0], V[1], 0]);
})();
function dialFrame([x, y, z]) {
	return G.frameOf([x, y, z], FACING, G.unit3([FACING[1], -FACING[0], 0]), [0, 0, 1]);
}
function dial(c, stemFrom) {
	const F = dialFrame(c);
	const out = [];
	if (stemFrom) out.push(tube([stemFrom, [c[0], c[1] - 0.2, c[2] - DIAL_R + 0.1]], 0.2, 'mid'));
	out.push(S(G.disc(-0.3, 0.1, DIAL_R, F, P), { tone: 'hi' }));
	const ticks = [];
	for (let i = 0; i <= 6; i++) {
		const a = HIGH - 0.35 + ((LOW + 0.35 - (HIGH - 0.35)) * i) / 6;
		ticks.push(seg(G.pointOf(F, 0.12, DIAL_R * 0.72, a), G.pointOf(F, 0.12, DIAL_R * 0.88, a)));
	}
	out.push(L(ticks.join(''), { tone: 'lo' }));
	return out.join('');
}
const needle = (c, a) => {
	const F = dialFrame(c);
	return L(seg(G.pointOf(F, 0.15, 0, 0), G.pointOf(F, 0.15, DIAL_R * 0.78, a)), { tone: 'hi' });
};
// The separator's gauge (TP2) holds steady: the compressor keeps up its pressure.
const TP2_AT = [SEP.x + 1.5, LINE_Y + 1.2, SEP_TOP + 0.6];
function tp2() {
	return dial(TP2_AT, [SEP.x + 1.2, LINE_Y + 0.6, SEP_TOP - 1]) + needle(TP2_AT, HIGH);
}
// The reservoir's gauge (Reservoirs, TP3) sags while the flange leaks, then recovers.
const RES_GAUGE = [RES.x, RES.y1 - 0.6, RES_Z + RES.r + 1.7];
const NEEDLE_FRAMES = 12;
const NEEDLE_FPS = 5;
function resGauge() {
	const out = [dial(RES_GAUGE, [RES.x, RES.y1 - 0.4, RES_Z + RES.r - 0.2])];
	const ease = (t) => t * t * (3 - 2 * t);
	const frames = Array.from({ length: NEEDLE_FRAMES }, (_, i) =>
		needle(RES_GAUGE, HIGH + ((LOW - HIGH) * i) / (NEEDLE_FRAMES - 1))
	);
	// One frame index per step of each span: down over the leak, back up after it. The needle sags
	// three quarters of the way to LOW, not to empty: the compressor is still filling the reservoir.
	const SAG = 0.75;
	const sweep = ([a, b], down) => {
		const n = Math.round((b - a) * NEEDLE_FPS);
		return Array.from({ length: n }, (_, i) => {
			const u = ease(n > 1 ? i / (n - 1) : 1);
			return Math.round((down ? u : 1 - u) * (NEEDLE_FRAMES - 1) * SAG);
		});
	};
	out.push(
		turning([T.leak, T.recover], frames, NEEDLE_FPS, [sweep(T.leak, true), sweep(T.recover, false)])
	);
	return out.join('');
}

// --- the leak ------------------------------------------------------------------------------------
// While the flange leaks, it pulses with the console's critical token and puffs of air hiss off it
// toward the viewer, fading as they spread.
function leak() {
	const F = alongZ(RES.x, LINE_Y, LEAK_Z);
	const halo = G.disc(-0.5, 0.5, PIPE_R + 1.1, F, P).outline;
	const keys = [key(0, ZERO, 0), key(T.leak[0], ZERO, 0)];
	for (let t = T.leak[0]; t + 0.62 <= T.leak[1] + 0.01; t += 0.9)
		keys.push(
			key(t, ZERO, 0),
			key(t + 0.08, ZERO, 1),
			key(t + 0.5, ZERO, 1),
			key(t + 0.62, ZERO, 0)
		);
	keys.push(key(PERIOD, ZERO, 0));
	const out = [
		keyed(
			keys,
			`<path class="fill-atai-critical/30 stroke-atai-critical" stroke-width="1.2" d="${halo}"/>`
		)
	];
	// The puffs: each leaves the flange's rim and drifts out and up, one after another.
	const PUFFS = 7;
	const LIFE = 0.9;
	const from = [RES.x, LINE_Y, LEAK_Z];
	for (let i = 0; i < PUFFS; i++) {
		const a = -0.4 + (i / (PUFFS - 1)) * 1.9;
		const dir = [Math.cos(a), Math.sin(a), 0.25 + 0.15 * (i % 3)];
		const rim = G.add3(from, G.mul3([dir[0], dir[1], 0], PIPE_R + 0.7));
		const far = G.add3(rim, G.mul3(dir, 4.2));
		const p = screenOf(far);
		const r0 = screenOf(rim);
		const off = [+(p[0] - r0[0]).toFixed(2), +(p[1] - r0[1]).toFixed(2)];
		const ks = [key(0, ZERO, 0)];
		for (let t0 = T.leak[0] + (i * LIFE) / PUFFS; t0 + LIFE <= T.leak[1]; t0 += LIFE)
			ks.push(
				key(t0, ZERO, 0),
				key(t0 + 0.1, ZERO, 1),
				key(t0 + LIFE * 0.6, [off[0] * 0.6, off[1] * 0.6], 1),
				key(t0 + LIFE, off, 0),
				key(t0 + LIFE, ZERO, 0)
			);
		ks.push(key(PERIOD, ZERO, 0));
		const [cx, cy] = at(rim);
		out.push(
			keyed(
				ks,
				`<circle class="fill-atai-critical" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="1.7"/>`
			)
		);
	}
	return out.join('');
}

const items = [
	ground(),
	motor(),
	coupling(),
	shaft(),
	housing(),
	fan(),
	separator(),
	pipes(),
	flow(DISCHARGE_ROUTE, PIPE_R, 5, 1.4),
	tp2(),
	dryer(),
	reservoir(),
	resGauge(),
	dryLine(),
	flow(DRY_ROUTE, PIPE_R, 5, 1.5),
	leak(),
	outlet(),
	flow(OUT_ROUTE, PIPE_R, 3, 0.9)
];

const LABEL =
	'The air production unit of a metro train on its skid: a motor drives a screw compressor whose cooler fan spins, and air runs through the oil separator and the twin air-dryer towers into the main reservoir and out to the pneumatic panel. Then a flange on the dryer outlet starts to leak, pulsing red and hissing air, and the reservoir pressure gauge sags as the agent flags it, while the compressor keeps running.';
writeModel({
	out: svgAt,
	width: WIDTH,
	height: HEIGHT,
	label: LABEL,
	body: items.join(''),
	fig: 'LFA',
	title: 'Air compressor',
	previewAt
});
