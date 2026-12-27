/* Deterministic Forward Kinematics stickman rig — JS mirror of rig.py.
 * Child joints are placed at a fixed bone length from the parent so limbs
 * never detach across poses, walk cycles, gestures, pointing, or sitting.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.SSRAMRig = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const BONE_LENGTHS = {
    spine: 52.0,
    neck: 16.0,
    head: 22.0,
    clavicle_l: 16.0,
    clavicle_r: 16.0,
    upper_arm_l: 30.0,
    upper_arm_r: 30.0,
    forearm_l: 28.0,
    forearm_r: 28.0,
    hip_l: 10.0,
    hip_r: 10.0,
    thigh_l: 36.0,
    thigh_r: 36.0,
    shin_l: 34.0,
    shin_r: 34.0,
  };

  const HIERARCHY = [
    ["pelvis", null, null],
    ["spine", "pelvis", "spine"],
    ["neck", "spine", "neck"],
    ["head", "neck", "head"],
    ["shoulder_l", "spine", "clavicle_l"],
    ["elbow_l", "shoulder_l", "upper_arm_l"],
    ["hand_l", "elbow_l", "forearm_l"],
    ["shoulder_r", "spine", "clavicle_r"],
    ["elbow_r", "shoulder_r", "upper_arm_r"],
    ["hand_r", "elbow_r", "forearm_r"],
    ["hip_l", "pelvis", "hip_l"],
    ["knee_l", "hip_l", "thigh_l"],
    ["foot_l", "knee_l", "shin_l"],
    ["hip_r", "pelvis", "hip_r"],
    ["knee_r", "hip_r", "thigh_r"],
    ["foot_r", "knee_r", "shin_r"],
  ];

  const VISEMES = ["A", "E", "I", "O", "U", "M", "rest"];
  const CONTINUITY_EPS = 1e-4;

  const POSES = {
    idle: {
      spine: -90, neck: 0, head: 0,
      clavicle_l: 168, upper_arm_l: 18, forearm_l: 12,
      clavicle_r: 12, upper_arm_r: 18, forearm_r: 12,
      hip_l: 100, thigh_l: 8, shin_l: 4,
      hip_r: 80, thigh_r: -8, shin_r: -4,
    },
    walk_a: {
      spine: -88, neck: 2, head: 1,
      clavicle_l: 150, upper_arm_l: 28, forearm_l: 20,
      clavicle_r: 28, upper_arm_r: -22, forearm_r: -8,
      hip_l: 118, thigh_l: 18, shin_l: 22,
      hip_r: 62, thigh_r: -16, shin_r: 10,
    },
    walk_b: {
      spine: -92, neck: -2, head: -1,
      clavicle_l: 186, upper_arm_l: -18, forearm_l: -6,
      clavicle_r: -6, upper_arm_r: 30, forearm_r: 18,
      hip_l: 78, thigh_l: -14, shin_l: 8,
      hip_r: 102, thigh_r: 20, shin_r: 24,
    },
    point: {
      spine: -90, neck: 4, head: 6,
      clavicle_l: 170, upper_arm_l: 16, forearm_l: 10,
      clavicle_r: -8, upper_arm_r: -6, forearm_r: -4,
      hip_l: 100, thigh_l: 6, shin_l: 2,
      hip_r: 80, thigh_r: -6, shin_r: -2,
    },
    gesture: {
      spine: -90, neck: -3, head: -4,
      clavicle_l: 200, upper_arm_l: -24, forearm_l: -30,
      clavicle_r: -20, upper_arm_r: -28, forearm_r: -26,
      hip_l: 102, thigh_l: 8, shin_l: 4,
      hip_r: 78, thigh_r: -8, shin_r: -4,
    },
    sit: {
      spine: -82, neck: 4, head: 2,
      clavicle_l: 150, upper_arm_l: 40, forearm_l: 50,
      clavicle_r: 30, upper_arm_r: 40, forearm_r: 50,
      hip_l: 20, thigh_l: 70, shin_l: 80,
      hip_r: 10, thigh_r: 70, shin_r: 80,
    },
    wave: {
      spine: -90, neck: 0, head: 8,
      clavicle_l: 170, upper_arm_l: 14, forearm_l: 10,
      clavicle_r: -70, upper_arm_r: -20, forearm_r: 40,
      hip_l: 100, thigh_l: 6, shin_l: 2,
      hip_r: 80, thigh_r: -6, shin_r: -2,
    },
  };

  function clamp01(t) {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    return t;
  }
  function easeInOutCubic(t) {
    t = clamp01(t);
    if (t < 0.5) return 4 * t * t * t;
    return 1 - Math.pow(-2 * t + 2, 3) / 2;
  }
  function spring(t) {
    t = clamp01(t);
    return 1 - Math.exp(-6 * t) * Math.cos(8 * t);
  }
  function hold(t) {
    return clamp01(t) < 1 ? 0 : 1;
  }
  const EASINGS = { easeInOutCubic, spring, hold, linear: clamp01 };

  function polar(origin, length, angleDeg) {
    const r = (angleDeg * Math.PI) / 180;
    return [origin[0] + length * Math.cos(r), origin[1] + length * Math.sin(r)];
  }
  function dist(a, b) {
    return Math.hypot(a[0] - b[0], a[1] - b[1]);
  }
  function lerp(a, b, t) {
    return a + (b - a) * t;
  }
  function lerpPose(a, b, t) {
    const out = {};
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    keys.forEach((k) => {
      out[k] = lerp(Number(a[k] || 0), Number(b[k] || 0), t);
    });
    return out;
  }

  function solve(angles, root, scale) {
    root = root || [0, 0];
    scale = scale == null ? 1 : scale;
    const joints = { pelvis: [Number(root[0]), Number(root[1])] };
    const worldHeading = { pelvis: -90 };
    for (let i = 0; i < HIERARCHY.length; i++) {
      const joint = HIERARCHY[i][0];
      const parent = HIERARCHY[i][1];
      const bone = HIERARCHY[i][2];
      if (!parent) continue;
      const length = BONE_LENGTHS[bone] * scale;
      const local = Number(angles[bone] || 0);
      const parentHeading = worldHeading[parent];
      let world;
      if (bone === "spine" || bone === "neck" || bone === "head") {
        world = bone === "spine" ? local : parentHeading + local;
      } else if (bone.indexOf("clavicle") === 0 || bone.indexOf("hip") === 0) {
        world = local;
      } else {
        world = parentHeading + local;
      }
      joints[joint] = polar(joints[parent], length, world);
      worldHeading[joint] = world;
    }
    return joints;
  }

  function continuityErrors(joints, scale) {
    scale = scale == null ? 1 : scale;
    const errors = [];
    for (let i = 0; i < HIERARCHY.length; i++) {
      const joint = HIERARCHY[i][0];
      const parent = HIERARCHY[i][1];
      const bone = HIERARCHY[i][2];
      if (!parent) continue;
      const expected = BONE_LENGTHS[bone] * scale;
      const actual = dist(joints[parent], joints[joint]);
      const delta = Math.abs(actual - expected);
      if (delta >= CONTINUITY_EPS) {
        errors.push({ joint, parent, bone, expected, actual, delta });
      }
    }
    return errors;
  }

  function letterViseme(ch) {
    const c = String(ch || "").toLowerCase();
    if ("aáàâä".indexOf(c) >= 0) return "A";
    if ("eéèêë".indexOf(c) >= 0) return "E";
    if ("iíìîïy".indexOf(c) >= 0) return "I";
    if ("oóòôö".indexOf(c) >= 0) return "O";
    if ("uúùûüw".indexOf(c) >= 0) return "U";
    if ("mbp".indexOf(c) >= 0) return "M";
    if (!c || /\s|[.,!?;:]/.test(c)) return "rest";
    return "E";
  }

  function visemesForText(text, start, end) {
    const letters = String(text || "").split("").filter((ch) => !/\s/.test(ch));
    if (!letters.length) {
      return [
        { t: start, viseme: "rest" },
        { t: end, viseme: "rest" },
      ];
    }
    const dur = Math.max(end - start, 1e-6);
    const step = dur / letters.length;
    const cues = [];
    let t = start;
    letters.forEach((ch) => {
      cues.push({ t: Math.round(t * 10000) / 10000, viseme: letterViseme(ch) });
      t += step;
    });
    cues.push({ t: Math.round(end * 10000) / 10000, viseme: "rest" });
    return cues;
  }

  function visemeAt(cues, t) {
    let current = "rest";
    (cues || []).forEach((cue) => {
      if (Number(cue.t) <= t) current = cue.viseme || "rest";
    });
    return VISEMES.indexOf(current) >= 0 ? current : "rest";
  }

  function walkCycle(phase) {
    const p = ((phase % 1) + 1) % 1;
    if (p < 0.5) return lerpPose(POSES.walk_a, POSES.walk_b, easeInOutCubic(p / 0.5));
    return lerpPose(POSES.walk_b, POSES.walk_a, easeInOutCubic((p - 0.5) / 0.5));
  }

  function selfTest() {
    let samples = 0;
    let maxDelta = 0;
    const cases = Object.keys(POSES).map((name) => [name, POSES[name]]);
    for (let i = 0; i < 24; i++) cases.push(["walk_" + i, walkCycle(i / 24)]);
    const roots = [[320, 240], [80, 400], [500, 120]];
    const scales = [1, 0.75, 1.25];
    for (let c = 0; c < cases.length; c++) {
      for (let r = 0; r < roots.length; r++) {
        for (let s = 0; s < scales.length; s++) {
          const joints = solve(cases[c][1], roots[r], scales[s]);
          const errs = continuityErrors(joints, scales[s]);
          samples += 1;
          errs.forEach((e) => {
            if (e.delta > maxDelta) maxDelta = e.delta;
          });
          if (errs.length) {
            return { ok: false, samples, max_delta: maxDelta, errors: errs, case: cases[c][0] };
          }
        }
      }
    }
    return { ok: maxDelta < CONTINUITY_EPS, samples, max_delta: maxDelta, eps: CONTINUITY_EPS };
  }

  return {
    BONE_LENGTHS,
    HIERARCHY,
    POSES,
    VISEMES,
    CONTINUITY_EPS,
    easeInOutCubic,
    spring,
    hold,
    EASINGS,
    solve,
    continuityErrors,
    letterViseme,
    visemesForText,
    visemeAt,
    walkCycle,
    selfTest,
  };
});
