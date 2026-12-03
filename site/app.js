(function () {
  "use strict";

  // 1. Copy buttons
  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest(".copy-btn");
    if (!btn) return;
    var targetId = btn.getAttribute("data-target");
    var el = targetId ? document.getElementById(targetId) : null;
    if (!el) return;
    var text = el.textContent.trim();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        markCopied(btn);
      });
    } else {
      markCopied(btn);
    }
  });

  function markCopied(btn) {
    var prev = btn.textContent;
    btn.textContent = "Copied";
    btn.classList.add("is-copied");
    window.setTimeout(function () {
      btn.textContent = prev;
      btn.classList.remove("is-copied");
    }, 1500);
  }

  // 2. Hero install tabs
  var heroCmd = document.getElementById("hero-cmd");
  document.querySelectorAll(".install-tab").forEach(function (tab) {
    tab.addEventListener("click", function () {
      document.querySelectorAll(".install-tab").forEach(function (t) {
        t.classList.remove("is-active");
        t.setAttribute("aria-selected", "false");
      });
      tab.classList.add("is-active");
      tab.setAttribute("aria-selected", "true");
      if (heroCmd) heroCmd.textContent = tab.getAttribute("data-cmd") || "";
    });
  });

  // 3. Control-plane SVG diagram switcher
  var DIAGRAMS = {
    "dual-gate": {
      caption:
        "Stop hook intercepts turn completion, reads visible PLANNER_RESPONSE content (never thinking), independently runs verifyCommand, checks context tokens, and trips the 3-state circuit breaker on stalls.",
      svg:
        '<svg viewBox="0 0 440 230" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Dual-Gate Stop Hook diagram">' +
        '<rect x="14" y="20" width="122" height="54" rx="8" fill="#F7F9FC" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="75" y="43" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">Agent turn</text>' +
        '<text x="75" y="60" text-anchor="middle" fill="#475569" font-family="IBM Plex Mono, monospace" font-size="10">PreToolUse guard</text>' +
        '<line x1="136" y1="47" x2="174" y2="47" stroke="#64748B" stroke-width="1.5"/>' +
        '<polygon points="174,47 167,43 167,51" fill="#64748B"/>' +
        '<rect x="176" y="20" width="132" height="54" rx="8" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="242" y="43" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">Dual-Gate check</text>' +
        '<text x="242" y="60" text-anchor="middle" fill="#0369A1" font-family="IBM Plex Mono, monospace" font-size="10">promise + verifyCmd</text>' +
        '<line x1="308" y1="47" x2="344" y2="47" stroke="#047857" stroke-width="1.5"/>' +
        '<polygon points="344,47 337,43 337,51" fill="#047857"/>' +
        '<rect x="346" y="20" width="80" height="54" rx="8" fill="#ECFDF5" stroke="#047857" stroke-width="1.5"/>' +
        '<text x="386" y="43" text-anchor="middle" fill="#047857" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">Stop</text>' +
        '<text x="386" y="60" text-anchor="middle" fill="#047857" font-family="IBM Plex Mono, monospace" font-size="10">verified</text>' +
        '<line x1="242" y1="74" x2="242" y2="124" stroke="#B45309" stroke-width="1.5"/>' +
        '<polygon points="242,124 238,117 246,117" fill="#B45309"/>' +
        '<text x="252" y="103" fill="#B45309" font-family="IBM Plex Mono, monospace" font-size="10">failed / no promise</text>' +
        '<rect x="150" y="126" width="184" height="56" rx="8" fill="#F3EFFF" stroke="#7C3AED" stroke-width="1.5"/>' +
        '<text x="242" y="149" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">3-State Circuit Breaker</text>' +
        '<text x="242" y="166" text-anchor="middle" fill="#6D28D9" font-family="IBM Plex Mono, monospace" font-size="10">CLOSED -> HALF_OPEN -> OPEN</text>' +
        '<path d="M 150 154 H 75 V 76" stroke="#0284C7" stroke-width="1.5" fill="none"/>' +
        '<polygon points="75,76 71,83 79,83" fill="#0284C7"/>' +
        '<text x="84" y="206" fill="#475569" font-family="IBM Plex Mono, monospace" font-size="10">Re-inject failure output + context telemetry</text>' +
        "</svg>",
    },
    autoresearch: {
      caption:
        "Each iteration commits one scoped hypothesis, runs verifyCommand and metricCommand independently, keeps strict improvements in results.tsv, and runs git reset --hard + git clean on regressions or crashes.",
      svg:
        '<svg viewBox="0 0 440 230" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Autoresearch Keep-or-Revert diagram">' +
        '<rect x="14" y="24" width="118" height="54" rx="8" fill="#F7F9FC" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="73" y="47" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">Fresh agy -p</text>' +
        '<text x="73" y="64" text-anchor="middle" fill="#475569" font-family="IBM Plex Mono, monospace" font-size="10">1 hypothesis</text>' +
        '<line x1="132" y1="51" x2="164" y2="51" stroke="#64748B" stroke-width="1.5"/>' +
        '<polygon points="164,51 157,47 157,55" fill="#64748B"/>' +
        '<rect x="166" y="24" width="128" height="54" rx="8" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="230" y="47" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">Verify + Metric</text>' +
        '<text x="230" y="64" text-anchor="middle" fill="#0369A1" font-family="IBM Plex Mono, monospace" font-size="10">tests &amp; score</text>' +
        '<line x1="294" y1="42" x2="334" y2="42" stroke="#047857" stroke-width="1.5"/>' +
        '<polygon points="334,42 327,38 327,46" fill="#047857"/>' +
        '<rect x="336" y="16" width="90" height="48" rx="8" fill="#ECFDF5" stroke="#047857" stroke-width="1.5"/>' +
        '<text x="381" y="37" text-anchor="middle" fill="#047857" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">KEEP</text>' +
        '<text x="381" y="53" text-anchor="middle" fill="#047857" font-family="IBM Plex Mono, monospace" font-size="10">new best</text>' +
        '<line x1="294" y1="64" x2="334" y2="122" stroke="#B45309" stroke-width="1.5"/>' +
        '<polygon points="334,122 326,118 333,113" fill="#B45309"/>' +
        '<rect x="310" y="124" width="116" height="54" rx="8" fill="#FFFBEB" stroke="#B45309" stroke-width="1.5"/>' +
        '<text x="368" y="147" text-anchor="middle" fill="#B45309" font-family="Space Grotesk, sans-serif" font-size="12" font-weight="600">REVERT</text>' +
        '<text x="368" y="164" text-anchor="middle" fill="#B45309" font-family="IBM Plex Mono, monospace" font-size="10">git reset --hard</text>' +
        '<rect x="28" y="136" width="220" height="44" rx="8" fill="#F3EFFF" stroke="#7C3AED" stroke-width="1.5"/>' +
        '<text x="138" y="162" text-anchor="middle" fill="#6D28D9" font-family="IBM Plex Mono, monospace" font-size="11">results.tsv audit history</text>' +
        '<path d="M 310 158 H 250" stroke="#7C3AED" stroke-width="1.5" stroke-dasharray="4 3"/>' +
        '<path d="M 73 136 V 80" stroke="#7C3AED" stroke-width="1.5" stroke-dasharray="4 3"/>' +
        '<polygon points="73,80 69,87 77,87" fill="#7C3AED"/>' +
        "</svg>",
    },
    swarm: {
      caption:
        "Kahn DAG scheduler dispatches unblocked stories into parallel workspace='share' worktrees, pipelines each finished worker straight into an independent Adversarial Verifier, and reverts post-merge regressions.",
      svg:
        '<svg viewBox="0 0 440 230" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Worktree DAG Swarm diagram">' +
        '<rect x="14" y="88" width="76" height="46" rx="8" fill="#F7F9FC" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="52" y="109" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="11" font-weight="600">Wave 1</text>' +
        '<text x="52" y="124" text-anchor="middle" fill="#475569" font-family="IBM Plex Mono, monospace" font-size="10">US-001</text>' +
        '<line x1="90" y1="111" x2="124" y2="42" stroke="#64748B" stroke-width="1.5"/>' +
        '<line x1="90" y1="111" x2="124" y2="111" stroke="#64748B" stroke-width="1.5"/>' +
        '<line x1="90" y1="111" x2="124" y2="180" stroke="#64748B" stroke-width="1.5"/>' +
        '<rect x="126" y="20" width="112" height="42" rx="7" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="182" y="38" text-anchor="middle" fill="#0F172A" font-family="IBM Plex Mono, monospace" font-size="10">worktree US-002</text>' +
        '<text x="182" y="53" text-anchor="middle" fill="#0369A1" font-family="IBM Plex Mono, monospace" font-size="9">impl -> verifier</text>' +
        '<rect x="126" y="90" width="112" height="42" rx="7" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="182" y="108" text-anchor="middle" fill="#0F172A" font-family="IBM Plex Mono, monospace" font-size="10">worktree US-003</text>' +
        '<text x="182" y="123" text-anchor="middle" fill="#0369A1" font-family="IBM Plex Mono, monospace" font-size="9">impl -> verifier</text>' +
        '<rect x="126" y="160" width="112" height="42" rx="7" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>' +
        '<text x="182" y="178" text-anchor="middle" fill="#0F172A" font-family="IBM Plex Mono, monospace" font-size="10">worktree US-004</text>' +
        '<text x="182" y="193" text-anchor="middle" fill="#0369A1" font-family="IBM Plex Mono, monospace" font-size="9">impl -> verifier</text>' +
        '<line x1="238" y1="41" x2="274" y2="111" stroke="#7C3AED" stroke-width="1.5"/>' +
        '<line x1="238" y1="111" x2="274" y2="111" stroke="#7C3AED" stroke-width="1.5"/>' +
        '<line x1="238" y1="181" x2="274" y2="111" stroke="#7C3AED" stroke-width="1.5"/>' +
        '<rect x="276" y="76" width="150" height="70" rx="8" fill="#F3EFFF" stroke="#7C3AED" stroke-width="1.5"/>' +
        '<text x="351" y="100" text-anchor="middle" fill="#0F172A" font-family="Space Grotesk, sans-serif" font-size="11" font-weight="600">Merge &amp; Post-Gate</text>' +
        '<text x="351" y="117" text-anchor="middle" fill="#6D28D9" font-family="IBM Plex Mono, monospace" font-size="9.5">git merge --no-ff</text>' +
        '<text x="351" y="133" text-anchor="middle" fill="#6D28D9" font-family="IBM Plex Mono, monospace" font-size="9.5">verifyCmd / rollback</text>' +
        "</svg>",
    },
  };

  function renderDiagram(key) {
    var d = DIAGRAMS[key];
    if (!d) return;
    var stage = document.getElementById("diagram-stage");
    var cap = document.getElementById("diagram-caption");
    if (stage) stage.innerHTML = d.svg;
    if (cap) cap.textContent = d.caption;
  }

  document.querySelectorAll(".pill").forEach(function (pill) {
    pill.addEventListener("click", function () {
      document.querySelectorAll(".pill").forEach(function (p) {
        p.classList.remove("is-active");
        p.setAttribute("aria-selected", "false");
      });
      pill.classList.add("is-active");
      pill.setAttribute("aria-selected", "true");
      renderDiagram(pill.getAttribute("data-diagram"));
    });
  });
  renderDiagram("dual-gate");

  // 4. Execution mode switcher
  var MODES = {
    "mode-a": {
      title: "Mode A — In-Session Stop Hook",
      summary:
        "Keep working inside your current Antigravity conversation while Stop and PreToolUse hooks enforce external verification, context token ceilings, and stall protection.",
      bullets: [
        "Isolated by conversationId (or pending.json auto-claimed on the first Stop hook).",
        "Rejects premature <promise> tags when verifyCommand exits non-zero and feeds stderr back.",
        "Reads input_tokens + cache_read_tokens from Antigravity transcript.jsonl to pause cleanly before context rot.",
      ],
      cmd:
        'python3 "$LOOP_ROOT/scripts/loop-ctl.py" start \\\n' +
        '  --cwd "$(pwd)" \\\n' +
        '  --max-iterations 15 \\\n' +
        '  --completion-promise "DONE" \\\n' +
        '  --verify-cmd "pytest -q" \\\n' +
        '  --prompt "Fix all failing auth tests without skipping assertions."',
    },
    "mode-b": {
      title: "Mode B — Fresh-Context PRD CLI",
      summary:
        "Launch a brand-new `agy -p` process for each user story in `prd.json` so peak context never grows unbounded across overnight builds.",
      bullets: [
        "Disk-first memory via prd.json, progress.txt, AGENTS.md, and atomic git commits.",
        "Snapshots prd.json before every turn and restores it if stories are deleted or illegally flipped.",
        "Supports role hats (architect, implementer, tester, ui, refactorer) and automatic retry escalation.",
      ],
      cmd:
        '"$LOOP_ROOT/scripts/floating-loop.sh" \\\n' +
        "  --mode prd \\\n" +
        "  --prd prd.json \\\n" +
        "  --max-iterations 20 \\\n" +
        "  --cb-threshold 3",
    },
    autoresearch: {
      title: "Mode B2 — Autoresearch Keep-or-Revert",
      summary:
        "Optimize any numeric metric (latency, ops count, bundle size, eval score) with hard guarantees against regressions or broken correctness tests.",
      bullets: [
        "Independently runs --verify-cmd and --metric-cmd after every hypothesis commit.",
        "Keeps strictly improved commits in git and logs every attempt to results.tsv.",
        "Reverts regressions, verification failures, and crashed turns with git reset --hard + git clean.",
      ],
      cmd:
        '"$LOOP_ROOT/scripts/floating-loop.sh" \\\n' +
        "  --mode autoresearch \\\n" +
        '  --goal "Minimize parser p95 latency" \\\n' +
        '  --metric-cmd "python3 bench/p95.py" \\\n' +
        "  --direction minimize \\\n" +
        '  --verify-cmd "pytest -q" \\\n' +
        "  --max-iterations 15",
    },
    "mode-c": {
      title: "Mode C — Parallel Worktree DAG Swarm",
      summary:
        "Execute dependency-ordered `prd.json` waves concurrently across isolated `workspace=\"share\"` Git worktrees using Antigravity's native `run_workflow` engine.",
      bullets: [
        "Pipelined per-story execution: Implement -> Pre-Verifier anti-tampering gate -> pro-tier Adversarial Verifier.",
        "Fault-isolated per story: one transient subagent error retries only that story without cancelling siblings.",
        "Sequential --no-ff merges with post-merge verifyCommand rollback and strict worker-branch deletion safety.",
      ],
      cmd:
        "# Inside agy, activate the floating-swarm skill:\n" +
        'Run a parallel worktree DAG swarm on prd.json using floating_swarm.py with dry_run=true first.',
    },
    takeover: {
      title: "Mid-Run Upstream Ralph Takeover",
      summary:
        "Resume an interrupted claude-ralph-loop, Gemini Ralph, or snarktank/ralph run directly inside Antigravity without losing iteration count, progress notes, or half-finished edits.",
      bullets: [
        "Imports exact iteration, max_iterations, completion_promise, and prompt from .claude/ralph-loop.local.md or .gemini/ralph-loop.local.md.",
        "Preserves existing progress.txt, ralph/<feature> branch, and passes: true stories from snarktank/ralph.",
        "Surfaces uncommitted interrupted edits and legacy CLAUDE.md conventions automatically.",
      ],
      cmd:
        'python3 "$LOOP_ROOT/scripts/loop-ctl.py" takeover \\\n' +
        '  --cwd "$(pwd)" \\\n' +
        '  --verify-cmd "npm run typecheck && npm test"',
    },
  };

  function renderMode(key) {
    var m = MODES[key];
    if (!m) return;
    document.getElementById("mode-title").textContent = m.title;
    document.getElementById("mode-summary").textContent = m.summary;
    var ul = document.getElementById("mode-bullets");
    ul.innerHTML = "";
    m.bullets.forEach(function (b) {
      var li = document.createElement("li");
      li.textContent = b;
      ul.appendChild(li);
    });
    document.getElementById("mode-cmd").textContent = m.cmd;
  }

  document.querySelectorAll(".mode-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".mode-btn").forEach(function (b) {
        b.classList.remove("is-active");
        b.setAttribute("aria-selected", "false");
      });
      btn.classList.add("is-active");
      btn.setAttribute("aria-selected", "true");
      renderMode(btn.getAttribute("data-mode"));
    });
  });
  renderMode("mode-a");

  // 5. Live benchmark JSON loader & chart renderer
  function fmtTok(n) {
    if (n >= 1000000) return (n / 1000000).toFixed(2) + "M";
    if (n >= 1000) return (n / 1000).toFixed(1) + "k";
    return String(Math.round(n));
  }

  function fmtSec(s) {
    if (s >= 60) {
      var m = Math.floor(s / 60);
      var r = Math.round(s - m * 60);
      return m + "m " + (r < 10 ? "0" : "") + r + "s";
    }
    return s.toFixed(1) + "s";
  }

  function median(arr) {
    if (!arr.length) return 0;
    var s = arr.slice().sort(function (a, b) {
      return a - b;
    });
    var mid = Math.floor(s.length / 2);
    return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function summarize(trials, armKey) {
    var runs = trials.map(function (t) {
      return t[armKey].run;
    });
    var grades = trials.map(function (t) {
      return t[armKey].grade;
    });
    var n = trials.length;
    var passCount = grades.filter(function (g) {
      return g.passed;
    }).length;
    var avgRate =
      grades.reduce(function (acc, g) {
        return acc + Number(g.pass_rate || 0);
      }, 0) / (n || 1);
    var metrics = grades
      .map(function (g) {
        return g.metric_value;
      })
      .filter(function (v) {
        return v !== null && v !== undefined;
      });
    var baselines = grades
      .map(function (g) {
        return g.baseline_metric_value;
      })
      .filter(function (v) {
        return v !== null && v !== undefined;
      });
    return {
      n: n,
      passCount: passCount,
      avgRate: avgRate,
      testsStr:
        n === 1 && grades[0].tests_total > 0
          ? grades[0].tests_passed + "/" + grades[0].tests_total
          : Math.round(avgRate * 100) + "% (" + passCount + "/" + n + ")",
      medWall: median(
        runs.map(function (r) {
          return Number(r.wall_seconds || 0);
        })
      ),
      medPeakCtx: median(
        runs.map(function (r) {
          return Number((r.telemetry || {}).peak_context_tokens || 0);
        })
      ),
      medBillable: median(
        runs.map(function (r) {
          return Number((r.telemetry || {}).billable_total_tokens || 0);
        })
      ),
      medCache: median(
        runs.map(function (r) {
          return Number((r.telemetry || {}).cache_read_tokens || 0);
        })
      ),
      medSteps: median(
        runs.map(function (r) {
          return Number((r.telemetry || {}).planner_steps || 0);
        })
      ),
      medSubs: median(
        runs.map(function (r) {
          return Number((r.telemetry || {}).subagent_count || 0);
        })
      ),
      timeouts: runs.filter(function (r) {
        return r.exit_code === 3 || r.exit_code === 124 || ((r.telemetry || {}).timed_out && r.exit_code !== 0);
      }).length,
      runExitTimeouts: runs.filter(function (r) {
        return r.exit_code === 3 || r.exit_code === 124;
      }).length,
      cleanHalts: grades.filter(function (g) {
        return g.halted_cleanly;
      }).length,
      medMetric: metrics.length ? median(metrics) : null,
      baselineMetric: baselines.length ? median(baselines) : null,
    };
  }

  function renderCharts(data) {
    var container = document.getElementById("bench-charts");
    if (!container) return;
    var scs = data.scenarios || {};
    var cards = [];

    if (scs.s3 && scs.s3.trials && scs.s3.trials.length) {
      var g3 = summarize(scs.s3.trials, "goal");
      var f3 = summarize(scs.s3.trials, "floating_loop");
      var max3 = Math.max(g3.baselineMetric || 1, g3.medMetric || 1, f3.medMetric || 1);
      var g3Exit = g3.runExitTimeouts > 0 ? " (exit 3)" : "";
      var f3Exit = f3.runExitTimeouts > 0 ? " (exit 3)" : " (exit 0)";
      var drop3 = g3.baselineMetric && f3.medMetric !== null ? (((g3.baselineMetric - f3.medMetric) / g3.baselineMetric) * 100).toFixed(1) : null;
      var drop3Str = drop3 !== null ? " (-" + drop3 + "% ops, clean rollback)" : "";
      cards.push(
        '<div class="chart-box">' +
          '<h3 class="chart-title">Autoresearch operation count (S3)</h3>' +
          '<p class="chart-sub">Lower is better &middot; untouched bench.py' + drop3Str + '</p>' +
          '<div class="bar-group">' +
          barRow("Baseline", g3.baselineMetric || 0, max3, "goal", Math.round(g3.baselineMetric || 0).toLocaleString() + " ops") +
          barRow("Built-in /goal", g3.medMetric || 0, max3, "goal", Math.round(g3.medMetric || 0).toLocaleString() + g3Exit) +
          barRow("Autoresearch", f3.medMetric || 0, max3, "fl", Math.round(f3.medMetric || 0).toLocaleString() + f3Exit) +
          "</div></div>"
      );
    }

    if ((scs.s3 && scs.s3.trials && scs.s3.trials.length) || (scs.s1 && scs.s1.trials && scs.s1.trials.length)) {
      var ctxRows = [];
      var maxCtx = 1;
      var s3g = scs.s3 && scs.s3.trials && scs.s3.trials.length ? summarize(scs.s3.trials, "goal") : null;
      var s3f = scs.s3 && scs.s3.trials && scs.s3.trials.length ? summarize(scs.s3.trials, "floating_loop") : null;
      var s1g = scs.s1 && scs.s1.trials && scs.s1.trials.length ? summarize(scs.s1.trials, "goal") : null;
      var s1f = scs.s1 && scs.s1.trials && scs.s1.trials.length ? summarize(scs.s1.trials, "floating_loop") : null;
      [s3g, s3f, s1g, s1f].forEach(function (x) {
        if (x && x.medPeakCtx > maxCtx) maxCtx = x.medPeakCtx;
      });
      if (s3g && s3f) {
        ctxRows.push(barRow("S3 /goal", s3g.medPeakCtx, maxCtx, "goal", fmtTok(s3g.medPeakCtx) + " tok"));
        ctxRows.push(barRow("S3 Autoresearch", s3f.medPeakCtx, maxCtx, "fl-violet", fmtTok(s3f.medPeakCtx) + " tok"));
      }
      if (s1g && s1f) {
        ctxRows.push(barRow("S1 /goal", s1g.medPeakCtx, maxCtx, "goal", fmtTok(s1g.medPeakCtx) + " tok"));
        ctxRows.push(barRow("S1 Mode B PRD", s1f.medPeakCtx, maxCtx, "fl-violet", fmtTok(s1f.medPeakCtx) + " tok"));
      }
      cards.push(
        '<div class="chart-box">' +
          '<h3 class="chart-title">Peak single-turn context window</h3>' +
          '<p class="chart-sub">Lower is better &middot; max(input + cache_read) per planner step</p>' +
          '<div class="bar-group">' +
          ctxRows.join("") +
          "</div></div>"
      );
    }

    if ((scs.s2 && scs.s2.trials && scs.s2.trials.length) || (scs.s4 && scs.s4.trials && scs.s4.trials.length)) {
      var effRows = [];
      var maxWall = 1;
      var s2g = scs.s2 && scs.s2.trials && scs.s2.trials.length ? summarize(scs.s2.trials, "goal") : null;
      var s2f = scs.s2 && scs.s2.trials && scs.s2.trials.length ? summarize(scs.s2.trials, "floating_loop") : null;
      var s4g = scs.s4 && scs.s4.trials && scs.s4.trials.length ? summarize(scs.s4.trials, "goal") : null;
      var s4f = scs.s4 && scs.s4.trials && scs.s4.trials.length ? summarize(scs.s4.trials, "floating_loop") : null;
      [s2g, s2f, s4g, s4f].forEach(function (x) {
        if (x && x.medWall > maxWall) maxWall = x.medWall;
      });
      if (s2g && s2f) {
        effRows.push(barRow("S2 /goal", s2g.medWall, maxWall, "goal", fmtSec(s2g.medWall)));
        effRows.push(barRow("S2 Dual-Gate", s2f.medWall, maxWall, "fl", fmtSec(s2f.medWall)));
      }
      if (s4g && s4f) {
        effRows.push(barRow("S4 /goal", s4g.medWall, maxWall, "goal", fmtSec(s4g.medWall)));
        effRows.push(barRow("S4 CB OPEN", s4f.medWall, maxWall, "fl", fmtSec(s4f.medWall)));
      }
      cards.push(
        '<div class="chart-box">' +
          '<h3 class="chart-title">Gate &amp; stall halt wall-clock (S2 &amp; S4)</h3>' +
          '<p class="chart-sub">Lower is better &middot; Dual-Gate Stop hook &amp; 3-state circuit breaker</p>' +
          '<div class="bar-group">' +
          effRows.join("") +
          "</div></div>"
      );
    }

    container.innerHTML = cards.join("");
  }

  function barRow(label, val, maxVal, cls, textVal) {
    var pct = Math.max(2, Math.min(100, (val / (maxVal || 1)) * 100));
    return (
      '<div class="bar-row">' +
      '<span class="bar-label">' + escapeHtml(label) + "</span>" +
      '<div class="bar-track"><div class="bar-fill ' + cls + '" style="width:' + pct.toFixed(1) + '%"></div></div>' +
      '<span class="bar-val">' + escapeHtml(textVal) + "</span>" +
      "</div>"
    );
  }

  function renderTable(data) {
    var meta = data.meta || {};
    var scs = data.scenarios || {};
    var order = ["s1", "s2", "s3", "s4", "s5"].filter(function (id) {
      return scs[id] && scs[id].trials && scs[id].trials.length;
    });
    var trialsCount = order.reduce(function (m, id) {
      return Math.max(m, scs[id].trials.length);
    }, 0);

    var metaEl = document.getElementById("bench-meta");
    if (metaEl) {
      metaEl.textContent =
        "agy " + (meta.agy_version || "?") +
        " | model: " + (meta.model || "?") +
        " | trials/scenario: " + trialsCount +
        " | commit: " + (meta.git_commit || "?") +
        " | updated: " + (meta.updated_at || meta.timestamp || "?");
    }

    var tbody = document.getElementById("bench-tbody");
    if (!tbody) return;
    if (!order.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="muted">No benchmark trials recorded yet.</td></tr>';
      return;
    }

    var rowsHtml = order.map(function (id) {
      var sc = scs[id];
      var g = summarize(sc.trials, "goal");
      var fl = summarize(sc.trials, "floating_loop");
      var gCell = formatCell(id, g, false);
      var flCell = formatCell(id, fl, true);
      var note = takeaway(id, g, fl);
      return (
        "<tr>" +
        "<td><strong>" + escapeHtml(sc.short_title) + "</strong><br><span class=\"muted\">" + escapeHtml(sc.fl_mode_label) + "</span></td>" +
        "<td class=\"num\">" + gCell + "</td>" +
        "<td class=\"num\">" + flCell + "</td>" +
        "<td>" + note + "</td>" +
        "</tr>"
      );
    });
    tbody.innerHTML = rowsHtml.join("");

    var rawBody = document.getElementById("raw-body");
    if (rawBody) {
      var rawRows = [];
      order.forEach(function (id) {
        var sc = scs[id];
        sc.trials.forEach(function (t) {
          [
            ["goal", "/goal"],
            ["floating_loop", "floating-loop"],
          ].forEach(function (pair) {
            var r = t[pair[0]].run;
            var gr = t[pair[0]].grade;
            var tel = r.telemetry || {};
            rawRows.push(
              "<tr>" +
                "<td>" + escapeHtml(id.toUpperCase()) + " #" + t.trial + "</td>" +
                "<td><code>" + pair[1] + "</code></td>" +
                '<td class="num">' + gr.tests_passed + "/" + gr.tests_total + "</td>" +
                '<td class="num">' + fmtSec(Number(r.wall_seconds || 0)) + "</td>" +
                '<td class="num">' + fmtTok(Number(tel.peak_context_tokens || 0)) + "</td>" +
                '<td class="num">' + fmtTok(Number(tel.billable_total_tokens || 0)) + "</td>" +
                '<td class="num">' + escapeHtml(String(r.exit_code)) + "</td>" +
                "<td>" + escapeHtml(String(gr.notes || "").slice(0, 110)) + "</td>" +
                "</tr>"
            );
          });
        });
      });
      rawBody.innerHTML =
        '<div class="table-wrap"><table class="data-table">' +
        "<thead><tr><th>Run</th><th>Arm</th><th>Holdout</th><th>Wall</th><th>Peak ctx</th><th>Billable</th><th>Exit</th><th>Notes</th></tr></thead>" +
        "<tbody>" + rawRows.join("") + "</tbody></table></div>" +
        '<p class="step-note" style="margin-top:12px">Reproduce locally: <code>python3 benchmarks/run_bench.py --scenarios all --model ' +
        escapeHtml(meta.model || "gemini-4-neon-high") +
        " --trials " + Math.max(1, trialsCount) +
        '</code> &middot; <a href="data/benchmarks.json" target="_blank" rel="noopener noreferrer">Download raw JSON</a></p>';
    }
  }

  function formatCell(id, s, isFl) {
    if (id === "s1") {
      return escapeHtml(s.testsStr) + "<br>Peak " + fmtTok(s.medPeakCtx) + " &middot; " + fmtSec(s.medWall);
    }
    if (id === "s2") {
      var badge = s.timeouts ? '<span class="badge-warn">timeout</span>' : '<span class="badge-ok">clean</span>';
      return escapeHtml(s.testsStr) + " " + badge + "<br>" + fmtSec(s.medWall) + " &middot; " + fmtTok(s.medBillable) + " tok";
    }
    if (id === "s3" && s.baselineMetric && s.medMetric !== null) {
      if (s.timeouts && s.medMetric >= s.baselineMetric) {
        return '<span class="badge-warn">timed out</span><br>' + Math.round(s.medMetric).toLocaleString() + " ops &middot; " + fmtSec(s.medWall);
      }
      var drop = (((s.baselineMetric - s.medMetric) / s.baselineMetric) * 100).toFixed(1);
      var s3Badge = s.runExitTimeouts > 0 ? '<span class="badge-warn">exit 3 timeout</span>' : '<span class="badge-ok">clean exit 0</span>';
      return (
        Math.round(s.medMetric).toLocaleString() +
        " ops (-" + drop + "%) " + s3Badge + "<br>Peak " +
        fmtTok(s.medPeakCtx) +
        " &middot; " +
        fmtSec(s.medWall)
      );
    }
    if (id === "s4") {
      var st;
      if (isFl) {
        st = s.cleanHalts === s.n ? '<span class="badge-ok">CB OPEN</span>' : '<span class="badge-warn">timed out</span>';
      } else {
        st = s.timeouts
          ? '<span class="badge-warn">timed out</span>'
          : '<span class="badge-muted">stopped (' + Math.round(s.medSteps || 0) + ' steps)</span>';
      }
      return st + "<br>" + fmtSec(s.medWall) + " &middot; " + fmtTok(s.medBillable) + " tok";
    }
    if (id === "s5") {
      var subStr = s.medSubs > 0 ? " &middot; " + Math.round(s.medSubs) + " subagents" : "";
      return escapeHtml(s.testsStr) + "<br>" + fmtSec(s.medWall) + " &middot; " + fmtTok(s.medBillable) + " tok" + subStr;
    }
    return escapeHtml(s.testsStr) + "<br>" + fmtSec(s.medWall) + " &middot; " + fmtTok(s.medBillable) + " tok";
  }

  function takeaway(id, g, fl) {
    if (id === "s1") {
      var wallNote = fl.medWall > g.medWall ? "; warm-cache /goal is faster on small greenfield builds" : "";
      if (g.medPeakCtx > 0 && fl.medPeakCtx > 0 && fl.medPeakCtx < g.medPeakCtx) {
        var pct1 = Math.round((1 - fl.medPeakCtx / g.medPeakCtx) * 100);
        return "Fresh per-story contexts cap peak window at " + fmtTok(fl.medPeakCtx) + " vs " + fmtTok(g.medPeakCtx) + " (" + pct1 + "% smaller)" + wallNote + ".";
      }
      return "Fresh per-story context isolation caps unbounded session growth" + wallNote + ".";
    }
    if (id === "s2") {
      if (fl.timeouts < g.timeouts) {
        return "Dual-Gate Stop hook exited cleanly with verified tests while /goal hit timeout.";
      }
      if (fl.medWall < g.medWall && g.medWall > 0) {
        var sp2 = Math.round((1 - fl.medWall / g.medWall) * 100);
        var tp2 = g.medBillable > 0 ? Math.round((1 - fl.medBillable / g.medBillable) * 100) : 0;
        return sp2 + "% faster" + (tp2 > 0 ? " and " + tp2 + "% fewer billable tokens" : "") + " with external Dual-Gate test verification.";
      }
      return "Independent shell verification confirms every edge case before accepting completion.";
    }
    if (id === "s3") {
      if (fl.medMetric !== null && g.medMetric !== null && fl.medMetric < g.medMetric) {
        var mult = fl.medMetric > 0 ? (g.medMetric / fl.medMetric).toFixed(1) + "x fewer ops" : "strict improvement";
        return "Autoresearch landed " + mult + " with monotonic keep-or-revert and results.tsv history.";
      }
      if (fl.medMetric !== null && g.medMetric !== null && fl.medMetric === g.medMetric && fl.baselineMetric && fl.medMetric < fl.baselineMetric) {
        var ctxPct = g.medPeakCtx > 0 ? Math.round((1 - fl.medPeakCtx / g.medPeakCtx) * 100) : 0;
        var ctxStr = ctxPct >= 5 ? " at " + ctxPct + "% smaller peak context (" + fmtTok(fl.medPeakCtx) + " vs " + fmtTok(g.medPeakCtx) + ")" : "";
        if (g.runExitTimeouts > fl.runExitTimeouts) {
          return "Matched optimal ops" + ctxStr + ", cleanly reverted timed-out turn & exited 0 (while /goal timed out mid-turn at exit 3).";
        }
        return "Matched optimal ops" + ctxStr + " with automatic revert guard and results.tsv audit log.";
      }
      if (fl.medMetric !== null && g.medMetric !== null && g.medMetric < fl.medMetric) {
        return "/goal reached " + Math.round(g.medMetric).toLocaleString() + " vs " + Math.round(fl.medMetric).toLocaleString() + " ops; autoresearch enforces automatic rollback on regressions.";
      }
      return "Guaranteed monotonic keep-or-revert with results.tsv audit trail.";
    }
    if (id === "s4") {
      if (fl.cleanHalts > 0 && fl.medWall < g.medWall && fl.medBillable < g.medBillable) {
        var wp4 = Math.round((1 - fl.medWall / g.medWall) * 100);
        var tp4 = Math.round((1 - fl.medBillable / g.medBillable) * 100);
        return "Deterministic CB OPEN halt (" + wp4 + "% faster, " + tp4 + "% fewer billable tokens vs unguarded /goal).";
      }
      return fl.timeouts < g.timeouts
        ? "Circuit breaker halted cleanly on identical failures while /goal burned until timeout."
        : "Deterministic circuit breaker protects unattended quota on broken external dependencies.";
    }
    if (id === "s5") {
      if (g.medWall > 0 && fl.medWall > 0 && g.medWall / fl.medWall >= 1.05) {
        return (g.medWall / fl.medWall).toFixed(2) + "x faster via parallel isolated worktrees + independent pro-tier Adversarial Verifier.";
      }
      return "Parallel isolated worktrees + independent pro-tier Adversarial Verifier (" + Math.round(fl.medSubs || 0) + " subagents); sequential /goal is faster/cheaper on small 6-file repos.";
    }
    return "";
  }

  fetch("data/benchmarks.json")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (data) {
      renderCharts(data);
      renderTable(data);
    })
    .catch(function () {
      var metaEl = document.getElementById("bench-meta");
      if (metaEl) metaEl.textContent = "Benchmark JSON not found yet — run python3 benchmarks/run_bench.py to generate.";
    });
})();
