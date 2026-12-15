'use strict';
const $ = (id) => document.getElementById(id);
const scenes = {
  camera: [
    'Camera',
    'Hard-surface modeling',
    '35 mm rangefinder',
    'Build a late-1960s rangefinder from scratch. Give it a champagne metal top plate, oxblood leatherette, coated glass and readable lens markings. The chassis must measure 138 × 38 × 80 mm, with 5% clearance at every image edge.',
  ],
  lamp: [
    'Desk lamp',
    'Mechanical animation',
    'A curious desk lamp',
    'Animate a red task lamp waking up, leaning forward and settling back into its first pose. The two arms have to stay connected, the base must stay still and the wrist must travel at least 12 cm.',
  ],
  bed: [
    'Blanket',
    'Cloth simulation',
    'A blanket falling onto a bed',
    'Drop a woven blanket from at least 35 cm above the mattress. Run a real cloth simulation so the fabric folds over the pillows, hangs off an edge and settles without cutting through the bed.',
  ],
  rts: [
    'RTS medic',
    'Character rigging',
    'A field medic on the march',
    'Model and rig a low-poly RTS field medic. Animate two complete strides with alternating arm swings, planted feet, shoulder rotation and a moving satchel. The last pose must flow into the first.',
  ],
  headphones: [
    'Headphones',
    'Reframing an existing animation',
    'Room for a headline',
    'Both sessions received the same moving headphones. Only the camera framing should change. Fit the product inside the marked area for all 48 frames, leave 37.5% clear on the right and use at least 90% of the available width or height.',
  ],
  game: [
    'Radio',
    'Optimizing an existing model',
    'A field radio for a web game',
    'Start with the same 37,032-triangle radio. Preserve the handle, knobs and grille in a GLB with at most 5,000 triangles, four materials and valid UVs. Reopen it and compare its silhouette against the source from three directions.',
  ],
};
const labels = ['Without skills', 'With skills'];
let data,
  briefs,
  key,
  runs,
  mode,
  guide,
  zoom,
  wire,
  stacked,
  reveal,
  cancelVideo = () => {};
const time = (ms) =>
  ms < 60000
    ? (ms / 1000).toFixed(1) + 's'
    : Math.floor(ms / 60000) + 'm ' + String(Math.floor(ms / 1000) % 60).padStart(2, '0') + 's';
const stat = (r) => time(r.durationMs) + ' · ' + r.calls + ' tool calls';
const total = (r) => Object.values(r.checks).filter(Boolean).length + ' / ' + Object.keys(r.checks).length;
const fmt = (n, digits = 2) =>
  n == null ? '—' : n.toLocaleString('en-US', { maximumFractionDigits: digits });
const shot = (r, label, css = '') =>
  '<img class="' +
  css +
  '" src="' +
  r.image +
  '" alt="' +
  scenes[key][0] +
  ' · ' +
  label +
  '" draggable="false">';
function dialog(title, html, wide = false) {
  $('modal').classList.toggle('wide', wide);
  $('modal-heading').textContent = title;
  $('content').innerHTML = html;
  $('modal').showModal();
  $('modal').scrollTop = 0;
}
function buttons() {
  const moving = runs.every((r) => r?.movie);
  const source = ['game', 'headphones'].includes(key);
  $('source').hidden = $('versus').hidden = !source;
  $('guide').hidden = key !== 'headphones';
  $('guide').setAttribute('aria-pressed', guide && !zoom);
  $('wire').hidden = key !== 'game';
  $('wire').setAttribute('aria-pressed', wire);
  $('wire').textContent = wire ? 'Color render' : 'Wireframe';
  $('stack').hidden = mode !== 'motion';
  $('stack').setAttribute('aria-pressed', stacked);
  $('stack').textContent = stacked ? 'Videos side by side' : 'Stack videos';
  $('expand').textContent = mode === 'motion' ? 'Full-size stills ↗' : 'Full size ↗';
  $('motion').hidden = !moving;
  $('detail').hidden = mode === 'motion';
  $('detail').setAttribute('aria-pressed', zoom);
  $('detail').textContent = zoom ? 'Full frame' : '2× detail';
  $('versus').disabled = mode === 'motion';
  for (const [id, m] of [
    ['pair', 'pair'],
    ['motion', 'motion'],
    ['split', 'split'],
  ])
    $(id).setAttribute('aria-pressed', mode === m);
}
function images() {
  const set = wire ? ['plain', 'skills'].map((c) => ({ image: 'media/radio-wire-' + c + '.webp' })) : runs;
  if ($('versus').value === 'pair' || mode === 'motion') return [set, labels];
  const i = $('versus').value === 'plain' ? 0 : 1;
  return [
    [{ image: wire ? 'media/radio-wire-source.webp' : 'media/source-' + key + '.webp' }, set[i]],
    ['Original', labels[i]],
  ];
}
function gallery() {
  cancelVideo();
  $('transport').hidden = true;
  const [files, names] = images();
  buttons();
  const over = mode === 'split';
  const lines = key === 'headphones' && guide && !zoom ? ' has-guide' : '';
  const stage = $('stage');
  stage.className =
    (over ? 'over ' : '') + (zoom && mode !== 'motion' ? 'zoom ' : '') + (mode === 'motion' ? 'movies' : '');
  stage.classList.toggle('wires', wire);
  stage.classList.toggle('stacked', stacked && mode === 'motion');
  const [focusX, focusY] = { camera: [49, 62], game: [49, 52], lamp: [45, 45], headphones: [33, 55] }[
    key
  ] || [50, 50];
  stage.style.setProperty('--focus', focusX + '% ' + focusY + '%');
  stage.style.setProperty('--origin', focusX / 2 + '%');
  if (over) {
    stage.innerHTML =
      '<div class="shot wipe' +
      lines +
      '">' +
      shot(files[0], names[0]) +
      shot(files[1], names[1], 'overlay') +
      '<span class="tag left">' +
      names[0] +
      '</span><span class="tag right">' +
      names[1] +
      '</span><span class="divider"></span><input type="range" min="0" max="100" value="50" aria-label="Reveal ' +
      names[0] +
      '"></div>';
    const input = stage.querySelector('input');
    input.value = reveal;
    const move = () => {
      reveal = Number(input.value);
      stage.firstElementChild.style.setProperty('--split', input.value + '%');
      input.setAttribute('aria-valuetext', input.value + '% ' + names[0]);
    };
    input.oninput = move;
    move();
    const drag = (e) => {
      const rect = input.getBoundingClientRect();
      input.value = (100 * (e.clientX - rect.left)) / rect.width;
      move();
    };
    input.onpointerdown = (e) => {
      if (e.button !== 0 || !e.isPrimary) return;
      if (e.pointerType === 'mouse') e.preventDefault();
      input.setPointerCapture(e.pointerId);
      input.focus({ preventScroll: true });
      drag(e);
    };
    input.onpointermove = (e) => {
      if (input.hasPointerCapture(e.pointerId)) drag(e);
    };
  } else {
    stage.innerHTML = files
      .map(
        (r, i) =>
          '<figure><figcaption>' +
          names[i] +
          '</figcaption><div class="shot' +
          lines +
          '">' +
          (mode === 'motion'
            ? '<video playsinline muted preload="auto" poster="' +
              r.image +
              '" src="' +
              r.movie +
              '" aria-label="' +
              names[i] +
              '"></video>'
            : shot(r, names[i])) +
          '</div></figure>',
      )
      .join('');
    if (mode === 'motion') playback();
  }
  $('hint').textContent = wire
    ? 'Mesh edges after GLB reimport. Compare the grille and tuning knobs.'
    : over
      ? 'Drag to compare. ' + (lines ? 'The dashed line marks the safe area.' : '')
      : mode === 'motion'
        ? 'Synchronized playback · 24 fps · Rendered from the saved scenes'
        : 'Select an image to inspect the full render.';
  stage.onclick = (e) => {
    if (e.target.tagName === 'IMG') dialog(e.target.alt, e.target.outerHTML, true);
  };
}
function playback() {
  const bar = $('transport');
  const videos = [...$('stage').querySelectorAll('video')];
  const [left, right] = videos;
  const count = key === 'bed' ? 96 : 48;
  const fps = 24;
  bar.innerHTML =
    '<button id="play">Play both</button><button id="restart">Restart</button><button id="speed" aria-label="Half speed" aria-pressed="false">½×</button><input id="seek" aria-label="Animation frame" type="range" min="1" max="' +
    count +
    '" value="1"><output id="frame" for="seek" aria-live="off">1 / ' +
    count +
    '</output>';
  bar.hidden = false;
  let playing = false,
    active = true,
    raf;
  const playButton = $('play'),
    seek = $('seek'),
    frameNumber = $('frame');
  const frameAt = (t) => Math.min(count, Math.floor(t * fps) + 1);
  const update = (frame) => {
    seek.value = frame;
    frameNumber.textContent = frame + ' / ' + count;
    seek.setAttribute('aria-valuetext', 'Frame ' + frame + ' of ' + count);
  };
  const jump = (n) => {
    // Target the middle of the frame to avoid rounding down at a boundary.
    for (const video of videos) video.currentTime = (n - 0.5) / fps;
    update(n);
  };
  const tick = () => {
    if (!playing || !active) return;
    const t = left.currentTime;
    if (Math.abs(t - right.currentTime) > 1 / fps && !right.seeking && right.readyState >= 2)
      right.currentTime = t;
    if (frameAt(t) !== Number(seek.value)) update(frameAt(t));
    raf = requestAnimationFrame(tick);
  };
  const pause = () => {
    playing = false;
    cancelAnimationFrame(raf);
    videos.forEach((v) => v.pause());
    playButton.textContent = 'Play both';
  };
  const play = async () => {
    playing = true;
    try {
      await Promise.all(videos.map((v) => v.play()));
      if (!active || !playing) return;
      playButton.textContent = 'Pause';
      cancelAnimationFrame(raf);
      tick();
    } catch {
      if (active) pause();
    }
  };
  videos.forEach((video) => {
    video.muted = true;
    video.loop = true;
    video.onerror = () => {
      if (!active) return;
      pause();
      $('hint').textContent = 'Video playback is unavailable. Use Slider or Side by side to compare stills.';
    };
  });
  playButton.onclick = () => {
    if (!playing) return play();
    pause();
    jump(frameAt(left.currentTime));
  };
  $('restart').onclick = () => {
    pause();
    jump(1);
    play();
  };
  $('speed').onclick = (e) => {
    const slow = left.playbackRate === 1;
    videos.forEach((v) => (v.playbackRate = slow ? 0.5 : 1));
    e.currentTarget.setAttribute('aria-pressed', slow);
  };
  seek.oninput = () => {
    pause();
    jump(Number(seek.value));
  };
  cancelVideo = () => {
    active = false;
    pause();
    cancelVideo = () => {};
  };
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) play();
  else jump(1);
}
function observations(r, i) {
  const m = r.metrics;

  switch (key) {
    case 'camera':
      return [
        i
          ? 'Deep knurling and a green reflection inside the lens. Bright highlights soften the viewfinder edges.'
          : 'Purple viewfinder windows, a small shutter lever and fine lettering around the lens.',
        fmt(m.width_pct) + '% of the image width. The tightest margin is ' + fmt(m.margin_pct) + '%.',
      ];
    case 'lamp':
      return [
        i
          ? 'A narrow shade over a drawing sheet, with a bright reflection on the desk.'
          : 'A wider shade, rolled plans and a visible spring along the upper arm.',
        fmt(m.wrist_travel_mm / 10, 1) +
          ' cm of wrist travel. The largest measured joint gap is ' +
          fmt(Math.max(m.elbow_gap_mm, m.wrist_gap_mm), 4) +
          ' mm.',
      ];
    case 'headphones':
      return [
        i
          ? 'Used the camera framing skill to fit the evaluated geometry.'
          : 'Calculated the fit directly from evaluated mesh vertices in Blender Python.',
        m.safe_frames +
          ' of 48 frames inside the safe area. ' +
          fmt(m.fill_pct) +
          '% of the available span used.',
      ];
    case 'game':
      return [
        fmt(m.triangles) +
          ' triangles after reimport, ' +
          fmt(100 * (1 - m.triangles / m.source_tris), 1) +
          '% below the source.',
        m.materials +
          ' materials. Lowest silhouette overlap across the three views was ' +
          fmt(Math.min(m.front_iou_pct, m.right_iou_pct, m.top_iou_pct)) +
          '%.',
      ];
    case 'rts':
      return [
        i
          ? 'The torso stays upright and the satchel swings alongside the leg.'
          : 'The upper body rocks from side to side and the arms swing wide.',
        m.bones +
          ' bones. Each foot reaches ' +
          fmt(m.left_lift_cm, 1) +
          ' cm and spends ' +
          m.left_contact_frames +
          ' of 48 frames within 1 cm of the ground.',
      ];
    case 'bed':
      return [
        i
          ? 'The fabric slides toward the foot of the bed and bunches at the near corner.'
          : 'The gold trim folds back over the pillows. The lower edge comes to rest across the foot of the bed.',
        'The lowest outer fold hangs ' +
          fmt(m.edge_drop_cm, 1) +
          ' cm below the mattress top. Average motion from frame 95 to 96 was ' +
          fmt(m.last_step_mm) +
          ' mm.',
      ];
    default:
      throw new Error('Unknown task');
  }
}
function results() {
  const [a, b] = runs;
  $('outputs').innerHTML = runs
    .map(
      (r, i) =>
        '<article><div><b>' +
        labels[i] +
        '</b><small>' +
        stat(r) +
        '</small></div><ul>' +
        observations(r, i)
          .map((x) => '<li>' + x + '</li>')
          .join('') +
        '</ul></article>',
    )
    .join('');
  const notes = {
    camera: [
      'Look at the lens and viewfinder',
      'Both chassis match the specified size. The version with skills fills more of the frame and has a more prominent lens. The other viewfinder is easier to distinguish against the metal.',
    ],
    lamp: [
      'Same loop, different reach',
      'Watch the joint at the shade and the base on the desk. Both return to the opening pose. The lamp without skills travels farther. The joint test measures the rig markers, so inspect the rendered connections too.',
    ],
    headphones: [
      'Why they look so similar',
      'The material, light, animation and camera direction were fixed. A close match is expected. The useful differences are the time to find the framing and how much of the safe area is used. Compare the original with either result to see the new crop.',
    ],
    game: [
      '572 fewer triangles',
      'The version with skills uses fewer triangles and matches the original outline more closely in each view. Both fit the budget. The silhouette check compares filled outlines, so inspect the grille and dial in the render.',
    ],
    rts: [
      'Two strides and an extra frame',
      'Both rigs match the opening pose at frame 49. Both also include that duplicate key in the playback range, which adds a short pause on every loop. The clips show frames 1–48 at 24 fps. Compare the lean of the torso and the time each boot stays on the ground.',
    ],
    bed: [
      'How much does the fabric settle?',
      'Both files include editable cloth and an internal bake. With skills the blanket hangs almost twice as far below the mattress, but it is still sliding at the end. Pause near frame 96 and compare the edge closest to the camera.',
    ],
  };
  const [title, note] = notes[key];
  $('takeaway').textContent = title;
  $('context').textContent = note;
  $('delta').textContent =
    'With skills, this run took ' +
    time(Math.abs(b.durationMs - a.durationMs)) +
    (b.durationMs > a.durationMs ? ' longer' : ' less') +
    ' and used ' +
    Math.abs(b.calls - a.calls) +
    (b.calls > a.calls ? ' more' : ' fewer') +
    ' tool calls.';
  const rows = [
    ['Elapsed time', (r) => time(r.durationMs)],
    ['Tool calls', (r) => r.calls],
    ['Failed calls', (r) => r.failedCalls],
    ['Checks passed', total],
  ];
  const measures = {
    camera: [
      ['Frame width', 'width_pct', '%'],
      ['Tightest margin', 'margin_pct', '%'],
    ],
    lamp: [
      ['Wrist travel', 'wrist_travel_mm', ' mm'],
      ['Loop pose error', 'closure_mm', ' mm'],
    ],
    rts: [
      ['Rig bones', 'bones', ''],
      ['Weighted meshes', 'weighted_meshes', ''],
      ['Character height', 'height_m', ' m'],
      ['Left foot lift', 'left_lift_cm', ' cm'],
      ['Right foot lift', 'right_lift_cm', ' cm'],
      ['Ground contact per foot', 'left_contact_frames', ' / 48'],
      ['Loop joint error', 'seam_mm', ' mm'],
      ['Playback end', 'playback_end', ''],
    ],
    bed: [
      ['Initial clearance', 'clearance_cm', ' cm'],
      ['Average drop', 'descent_cm', ' cm'],
      ['Edge drop', 'edge_drop_cm', ' cm'],
      ['Motion from 95 to 96', 'last_step_mm', ' mm'],
    ],
    headphones: [
      ['Frames inside', 'safe_frames', ' / 48'],
      ['Safe area fill', 'fill_pct', '%'],
      ['Right margin', 'right_clear_pct', '%'],
    ],
    game: [
      ['Triangles', 'triangles', ''],
      ['Materials', 'materials', ''],
      ['Front overlap', 'front_iou_pct', '%'],
      ['Side overlap', 'right_iou_pct', '%'],
      ['Top overlap', 'top_iou_pct', '%'],
    ],
  };
  for (const [name, field, unit] of measures[key] || [])
    rows.push([name, (r) => (r.metrics[field] == null ? '—' : fmt(r.metrics[field]) + unit)]);
  const checks = Array.from(new Set(runs.flatMap((r) => Object.keys(r?.checks || {}))));
  const table = (list) =>
    '<table><thead><tr><th>Measurement</th><th>Without skills</th><th>With skills</th></tr></thead><tbody>' +
    list
      .map(
        ([name, fn]) =>
          '<tr><th scope="row">' +
          name +
          '</th>' +
          runs.map((r) => '<td>' + (r ? fn(r) : '—') + '</td>').join('') +
          '</tr>',
      )
      .join('') +
    '</tbody></table>';
  $('metrics').innerHTML =
    table(rows) +
    (checks.length
      ? '<details><summary>All technical checks</summary>' +
        table(
          checks.map((k) => [
            k,
            (r) => (r.checks[k] == null ? '—' : r.checks[k] ? 'Pass' : '<strong class="fail">Fail</strong>'),
          ]),
        ) +
        '</details>'
      : '');
  $('skill-links').innerHTML =
    '<strong>Skills opened</strong> ' +
    b.skillsRead
      .map(
        (s) =>
          '<a href="https://github.com/EL4CTEO/blender-skills/blob/' +
          data.packCommit +
          '/skills/' +
          s +
          '/SKILL.md">' +
          s.replace('blender-', '').replaceAll('-', ' ') +
          '</a>',
      )
      .join(' · ');
}
function render() {
  const hash = location.hash.slice(1);
  const aliases = { blanket: 'bed', soldier: 'rts', radio: 'game' };
  key = Object.hasOwn(scenes, hash) ? hash : Object.hasOwn(aliases, hash) ? aliases[hash] : 'camera';
  reveal = 50;
  runs = ['plain', 'skills'].map((c) => data.runs.find((r) => r.task === key && r.condition === c));
  const scene = scenes[key];
  guide = key === 'headphones';
  zoom = wire = stacked = false;
  mode = ['bed', 'rts', 'lamp'].includes(key) && runs.every((r) => r?.movie) ? 'motion' : 'split';
  $('versus').value = 'pair';
  if (!$('scenes').childElementCount) {
    $('scenes').innerHTML = Object.entries(scenes)
      .map(([k, s]) => '<button data-scene="' + k + '">' + s[0] + '</button>')
      .join('');
  }
  for (const tab of $('scenes').children) tab.setAttribute('aria-pressed', tab.dataset.scene === key);
  document.title = scene[0] + ' · With and without skills · Blender Agent Skills';
  const selected = $('scenes').querySelector('[aria-pressed=true]');
  $('scenes').scrollLeft =
    selected.offsetLeft - $('scenes').offsetLeft - ($('scenes').clientWidth - selected.offsetWidth) / 2;
  $('setup').open = innerWidth > 700;
  $('kind').textContent = scene[1];
  $('name').textContent = scene[2];
  $('description').textContent = scene[3];
  $('conditions').innerHTML = labels
    .map(
      (label, i) =>
        '<div><b>' +
        label +
        '</b><q>' +
        (i ? briefs.conditions.skills.split(' Do not edit')[0] : briefs.conditions.plain) +
        '</q></div>',
    )
    .join('');
  $('status').hidden = true;
  gallery();
  results();
}
$('scenes').onclick = (e) => {
  if (e.target.dataset.scene) location.hash = e.target.dataset.scene;
};
for (const id of ['pair', 'split', 'motion'])
  $(id).onclick = () => {
    mode = id;
    zoom = false;
    if (mode === 'motion') $('versus').value = 'pair';
    gallery();
  };
$('guide').onclick = () => {
  guide = zoom || !guide;
  zoom = false;
  if (mode === 'motion') {
    $('stage')
      .querySelectorAll('.shot')
      .forEach((el) => el.classList.toggle('has-guide', guide));
    buttons();
  } else gallery();
};
$('wire').onclick = () => {
  wire = !wire;
  zoom = false;
  gallery();
};
$('stack').onclick = () => {
  stacked = !stacked;
  $('stage').classList.toggle('stacked', stacked);
  buttons();
};
$('detail').onclick = () => {
  zoom = !zoom;
  gallery();
};
$('versus').onchange = () => {
  mode = 'split';
  gallery();
};
$('source').onclick = () =>
  dialog(
    'Original scene',
    '<img src="media/source-' + key + '.webp" alt="Original ' + scenes[key][0] + '">',
    true,
  );
$('expand').onclick = () => {
  const [files, names] = images();
  dialog(
    scenes[key][2],
    files.map((r, i) => (r ? '<h3>' + names[i] + '</h3>' + shot(r, names[i]) : '')).join(''),
    true,
  );
};
$('prompt').onclick = () => {
  dialog(
    'Exact prompts',
    '<p>Each session received a single message. Only the paragraph about access to skills changed.</p>' +
      labels
        .map(
          (label, i) =>
            '<details ' +
            (!i ? 'open' : '') +
            '><summary>' +
            label +
            '</summary><button class="copy">Copy prompt</button><pre></pre></details>',
        )
        .join(''),
  );
  $('content')
    .querySelectorAll('pre')
    .forEach((el, i) => {
      el.textContent = [briefs.common, briefs.conditions[i ? 'skills' : 'plain'], briefs.tasks[key]].join(
        '\n\n',
      );
      const btn = el.previousElementSibling;
      btn.onclick = async () => {
        try {
          await navigator.clipboard.writeText(el.textContent);
          btn.textContent = 'Copied';
        } catch {
          const sel = getSelection(),
            range = document.createRange();
          range.selectNodeContents(el);
          sel.removeAllRanges();
          sel.addRange(range);
          btn.textContent = 'Text selected';
        }
      };
    });
};
$('method').onclick = () =>
  dialog(
    'How we tested',
    '<p>Each pair used Claude Code 2.1.348 with Sonnet 5.5 at high effort on one Windows PC running Blender 5.3.1. Sessions ran in parallel in separate folders. Each had 30 minutes and one prompt. They could inspect previews and revise their own work before finishing. Delegation and MCP access were disabled.</p><p>Both sides started with the same task and input files. One also received a <a href="https://github.com/EL4CTEO/blender-skills/tree/' +
      data.packCommit +
      '/skills">fixed copy of the skills</a>. A separate Blender script reopened the output files and ran the technical checks.</p><p>Stills show the original render pixels. The animation previews were rendered from the saved scenes at 960 × 640 and 24 fps. Technical checks do not rate aesthetics. Time includes tool calls, file inspection and rendering on shared hardware. Each task has one result per condition. Failed and denied calls count toward the total.</p><p><a href="https://github.com/EL4CTEO/blender-skills/tree/main/docs/comparison/protocol">Read the protocol and inspect the Blender checks ↗</a></p>',
  );
$('close').onclick = () => $('modal').close();
$('modal').onclick = (e) => {
  if (e.target === $('modal')) $('modal').close();
};
window.addEventListener('hashchange', () => {
  if (data) render();
});
async function load() {
  const read = async (p) => {
    const r = await fetch(p, { cache: 'no-cache' });
    if (!r.ok) throw Error(p);
    return r.json();
  };
  [data, briefs] = await Promise.all([read('results.json'), read('protocol/briefs.json')]);
  $('allruns').querySelector('tbody').innerHTML = Object.entries(scenes)
    .map(([id, scene]) => {
      const cells = ['plain', 'skills'].map((c) => {
        const r = data.runs.find((r) => r.task === id && r.condition === c);
        return '<td>' + time(r.durationMs) + ' <span>' + r.calls + ' calls</span></td>';
      });
      return '<tr><th scope="row"><a href="#' + id + '">' + scene[0] + '</a></th>' + cells.join('') + '</tr>';
    })
    .join('');
  $('allruns').onclick = (e) => {
    if (e.target.closest('a')) $('scenes').scrollIntoView({ block: 'start' });
  };
  render();
}
load().catch(() => {
  $('status').textContent = 'Unable to load the results. Please refresh the page.';
});
