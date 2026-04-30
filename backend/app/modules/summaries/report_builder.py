"""Fill the MeetExec HTML report template with real meeting data + GPT prose."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any


# ── HTML Template ──────────────────────────────────────────────────────────────
# Embedded as a string so no file I/O is needed.
# Placeholders use {{KEY}} syntax — filled by fill_template() below.

_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MeetExec &mdash; {{MEETING_TITLE}} Summary</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;0,9..40,600;0,9..40,700;1,9..40,400&family=DM+Mono:wght@400;500&display=swap');
  *,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
  :root{
    --bg:#f5f6f8;--bg-card:#fff;--fg:#16192a;--fg2:#3d4257;--fg3:#6b7194;
    --accent:#2a5bd7;--accent-light:#dde8ff;--green:#0a8f6e;--green-light:#d0f5ec;
    --amber:#c97a00;--amber-light:#fff3d0;--rose:#c92626;--rose-light:#ffe0e0;
    --purple:#6633cc;--purple-light:#ede9ff;--navy:#16192a;--radius:10px;
    --shadow:0 1px 4px rgba(0,0,0,.07),0 1px 2px rgba(0,0,0,.05);
    --shadow-md:0 4px 12px rgba(0,0,0,.08);
  }
  body{font-family:'DM Sans',-apple-system,system-ui,sans-serif;background:var(--bg);color:var(--fg);line-height:1.65;-webkit-font-smoothing:antialiased}
  .container{max-width:980px;margin:0 auto;padding:0 28px}

  /* Hero */
  .hero{background:linear-gradient(140deg,#0f1220 0%,#0d1f4a 55%,#0a2a5e 100%);color:#fff;padding:56px 0 44px;text-align:center}
  .hero-badge{display:inline-flex;align-items:center;gap:8px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);color:#a0b4d8;font-size:11px;font-weight:600;letter-spacing:1.8px;text-transform:uppercase;padding:6px 18px;border-radius:20px;margin-bottom:20px}
  .hero-badge .dot{width:7px;height:7px;border-radius:50%;background:#5b9cf6;display:inline-block}
  .hero h1{font-size:36px;font-weight:700;letter-spacing:-.5px;margin-bottom:8px;line-height:1.15;color:#fff}
  .hero .subtitle{font-size:15px;color:#8ba4cb;margin-bottom:28px;max-width:540px;margin-left:auto;margin-right:auto}
  .hero-meta{display:flex;gap:20px;justify-content:center;flex-wrap:wrap;font-size:13px;color:#8ba4cb}
  .hero-meta strong{color:#d4e3ff}
  .hero-meta .meta-item{display:flex;align-items:center;gap:6px}

  /* TOC */
  .toc{background:var(--bg-card);border:1px solid #e4e8f0;border-radius:var(--radius);padding:24px 32px;margin:28px auto;box-shadow:var(--shadow)}
  .toc h3{font-size:11px;text-transform:uppercase;letter-spacing:1.5px;color:var(--fg3);margin-bottom:14px;font-weight:600}
  .toc ol{columns:2;column-gap:40px;padding-left:18px}
  .toc li{font-size:13.5px;padding:4px 0;color:var(--fg2);break-inside:avoid}
  .toc a{color:var(--accent);text-decoration:none}
  .toc a:hover{text-decoration:underline}

  /* Content */
  .content{padding:12px 0 72px}
  h2{font-size:22px;font-weight:700;color:var(--navy);margin:48px 0 8px;padding-bottom:10px;border-bottom:2px solid #e4e8f0;display:flex;align-items:center;gap:12px}
  h2 .section-num{background:var(--accent);color:#fff;font-size:12px;font-weight:700;width:28px;height:28px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0}
  h3{font-size:16px;font-weight:600;color:var(--fg);margin:24px 0 10px}
  h4{font-size:13.5px;font-weight:600;color:var(--fg2);margin:16px 0 8px}
  p,li{font-size:14.5px;color:var(--fg2)}
  p{margin-bottom:12px}
  ul,ol{padding-left:20px;margin-bottom:12px}
  li{margin-bottom:5px}

  /* Cards */
  .card{background:var(--bg-card);border-radius:var(--radius);box-shadow:var(--shadow);padding:22px;margin-bottom:18px;border:1px solid #e8ecf2}
  .card h4{margin-top:0}
  .grid-2{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px}
  @media(max-width:720px){.grid-2{grid-template-columns:1fr}}

  /* Stats */
  .stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:20px 0}
  .stat-card{background:linear-gradient(135deg,#eef2ff,#e6eefb);border-radius:var(--radius);padding:20px;text-align:center;border:1px solid #d4ddf5}
  .stat-card .stat-num{font-size:28px;font-weight:700;color:var(--accent);line-height:1.1}
  .stat-card .stat-label{font-size:11px;color:var(--fg3);text-transform:uppercase;letter-spacing:.5px;margin-top:4px}
  .stat-card.green-stat{background:linear-gradient(135deg,#ecfdf5,#d0f5ec);border-color:#8ae0c8}
  .stat-card.green-stat .stat-num{color:var(--green)}
  .stat-card.amber-stat{background:linear-gradient(135deg,#fffbeb,#fff3d0);border-color:#f0d080}
  .stat-card.amber-stat .stat-num{color:var(--amber)}
  .stat-card.rose-stat{background:linear-gradient(135deg,#fff5f5,#ffe0e0);border-color:#f5a0a0}
  .stat-card.rose-stat .stat-num{color:var(--rose)}
  .stat-card.purple-stat{background:linear-gradient(135deg,#f5f0ff,#ede9ff);border-color:#c0a8f0}
  .stat-card.purple-stat .stat-num{color:var(--purple)}

  /* Tables */
  table{width:100%;border-collapse:collapse;margin:14px 0;font-size:13.5px}
  th{background:var(--navy);color:#fff;padding:10px 14px;text-align:left;font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.6px}
  td{padding:10px 14px;border-bottom:1px solid #e8ecf2;color:var(--fg2)}
  tr:nth-child(even) td{background:#f8fafe}
  tr:hover td{background:#eef3ff}

  /* Callouts */
  .callout{display:flex;gap:14px;padding:15px 18px;border-radius:var(--radius);margin:16px 0;font-size:14px;line-height:1.6;border:1px solid transparent}
  .callout-icon{font-size:18px;flex-shrink:0;margin-top:1px}
  .callout.info{background:#eef4ff;border-color:#c0d4f8;color:#1a3a80}
  .callout.warn{background:var(--amber-light);border-color:#f0d080;color:#7a4a00}
  .callout.success{background:var(--green-light);border-color:#8ae0c8;color:#065040}

  /* Tags */
  .tag{display:inline-block;font-size:11px;font-weight:600;padding:2px 9px;border-radius:20px;margin:2px;letter-spacing:.3px}
  .tag.blue{background:var(--accent-light);color:#1a3a9e}
  .tag.green{background:var(--green-light);color:#065040}
  .tag.amber{background:var(--amber-light);color:#7a4a00}
  .tag.rose{background:var(--rose-light);color:#7a1a1a}
  .tag.gray{background:#eeeff4;color:#44485e}

  /* Section cards */
  .section-card{border-radius:var(--radius);margin-bottom:22px;overflow:hidden;box-shadow:var(--shadow-md);border:1px solid rgba(0,0,0,.07)}
  .section-header{padding:18px 24px 16px;color:#fff;display:flex;align-items:center;gap:14px}
  .section-icon{width:40px;height:40px;border-radius:8px;background:rgba(255,255,255,.15);display:flex;align-items:center;justify-content:center;font-size:18px;flex-shrink:0}
  .section-title{font-size:16px;font-weight:700;color:#fff;margin-bottom:2px}
  .section-sub{font-size:12px;opacity:.75;color:#fff}
  .section-body{background:var(--bg-card)}
  .section-cols-2{display:grid;grid-template-columns:1fr 1fr;gap:0}
  @media(max-width:680px){.section-cols-2{grid-template-columns:1fr}}
  .section-col{padding:18px 22px}
  .section-col:not(:last-child){border-right:1px solid #e8ecf2}
  .section-col-title{font-size:10.5px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase;margin-bottom:12px;padding-bottom:8px;border-bottom:2px solid #e8ecf2;color:var(--fg3)}
  .section-cols{display:grid;grid-template-columns:1fr 1fr 1fr;gap:0}
  @media(max-width:760px){.section-cols{grid-template-columns:1fr}}
  .context-box{padding:14px 22px;background:#f8f9fc;border-bottom:1px solid #e8ecf2;font-size:14px;color:var(--fg2);line-height:1.65}
  .context-box strong{color:var(--fg);font-weight:600}
  .decision-block{border-left:3px solid var(--accent);background:#f4f7ff;padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:10px;font-size:14px;color:var(--fg);line-height:1.6}
  .decision-meta{font-size:12px;color:var(--fg3);margin-top:6px;display:flex;gap:16px;flex-wrap:wrap}
  .row-item{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid #f0f2f8;font-size:13.5px;line-height:1.55;color:var(--fg2);align-items:flex-start}
  .row-item:last-child{border-bottom:none}
  .row-dot{width:7px;height:7px;border-radius:50%;flex-shrink:0;margin-top:7px}
  .row-num{font-size:10px;font-weight:700;color:#fff;width:20px;height:20px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:2px}

  /* Task items */
  .task-item{display:flex;gap:14px;padding:12px 0;border-bottom:1px solid #f0f2f8;align-items:flex-start}
  .task-item:last-child{border-bottom:none}
  .task-num{font-size:11px;font-weight:700;color:#fff;background:var(--accent);width:22px;height:22px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:2px}
  .task-content{flex:1}
  .task-title{font-size:14px;font-weight:600;color:var(--fg);margin-bottom:4px}
  .task-detail{font-size:12.5px;color:var(--fg3)}
  .task-badges{margin-top:6px;display:flex;flex-wrap:wrap;gap:6px}
  .priority-high{background:var(--rose-light);color:#7a1a1a;border:1px solid #f5a0a0;font-size:11px;font-weight:600;padding:1px 8px;border-radius:20px}
  .priority-medium{background:var(--amber-light);color:#7a4a00;border:1px solid #f0d080;font-size:11px;font-weight:600;padding:1px 8px;border-radius:20px}
  .priority-low{background:#eeeff4;color:#44485e;border:1px solid #d8dce8;font-size:11px;font-weight:600;padding:1px 8px;border-radius:20px}
  .status-badge{display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:600;padding:2px 9px;border-radius:20px}
  .status-badge::before{content:'';width:6px;height:6px;border-radius:50%;display:inline-block;flex-shrink:0}
  .status-approved{background:var(--green-light);color:#065040;border:1px solid #8ae0c8}
  .status-approved::before{background:var(--green)}
  .status-pending{background:var(--purple-light);color:#3a1880;border:1px solid #c0a8f0}
  .status-pending::before{background:var(--purple)}
  .status-confirm{background:var(--amber-light);color:#7a4a00;border:1px solid #f0d080}
  .status-confirm::before{background:var(--amber)}
  .status-blocked{background:var(--rose-light);color:#7a1a1a;border:1px solid #f5a0a0}
  .status-blocked::before{background:var(--rose)}
  .confidence-wrap{display:flex;align-items:center;gap:8px}
  .confidence-bar{flex:1;height:6px;background:#e4e8f0;border-radius:3px;overflow:hidden;max-width:80px}
  .confidence-fill{height:100%;border-radius:3px;background:var(--green)}
  .confidence-label{font-size:12px;font-weight:600;color:var(--fg2)}

  /* Attendees */
  .attendee-row{display:flex;align-items:center;gap:14px;padding:10px 0;border-bottom:1px solid #f0f2f8}
  .attendee-row:last-child{border-bottom:none}
  .avatar{width:36px;height:36px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;color:#fff;flex-shrink:0}
  .attendee-info{flex:1}
  .attendee-name{font-size:14px;font-weight:600;color:var(--fg)}
  .attendee-email{font-size:12px;color:var(--fg3)}

  /* Transcript */
  .transcript-segment{border-bottom:1px solid #f0f2f8;padding:12px 0}
  .transcript-segment:last-child{border-bottom:none}
  .transcript-meta{display:flex;justify-content:space-between;align-items:center;margin-bottom:4px}
  .transcript-speaker{font-size:12.5px;font-weight:700;color:var(--accent)}
  .transcript-time{font-size:12px;color:var(--fg3)}
  .transcript-text{font-size:13.5px;color:var(--fg2);line-height:1.6}

  /* Pipeline */
  .pipeline{display:flex;flex-direction:column;gap:4px;padding:20px}
  .pipeline-step{display:flex;align-items:flex-start;gap:14px;padding:10px 0;position:relative}
  .pipeline-step:not(:last-child)::after{content:'';position:absolute;left:15px;top:38px;width:2px;height:calc(100% - 12px);background:#e4e8f0}
  .pipeline-icon{width:32px;height:32px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:14px;flex-shrink:0;position:relative;z-index:1}
  .pipeline-icon.done{background:var(--green-light);border:2px solid var(--green);color:var(--green)}
  .pipeline-icon.active{background:var(--accent-light);border:2px solid var(--accent);color:var(--accent)}
  .pipeline-icon.pending{background:#f0f2f8;border:2px solid #d0d4e0;color:var(--fg3)}
  .pipeline-label{font-size:14px;font-weight:600;color:var(--fg)}
  .pipeline-sublabel{font-size:12px;color:var(--fg3);margin-top:2px}
  .progress-bar-wrap{background:#e4e8f0;height:8px;border-radius:4px;overflow:hidden;margin:8px 0 4px}
  .progress-bar-fill{height:100%;border-radius:4px;background:linear-gradient(90deg,var(--accent),#5b9cf6)}

  /* Deliverables */
  .deliverables{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
  .deliverable{background:#eef2ff;border:1px solid #c8d4f8;border-radius:6px;padding:4px 12px;font-size:12px;font-weight:500;color:#1a3a9e}

  /* Priority rows */
  .priority-row-high td:first-child{border-left:3px solid var(--rose)}
  .priority-row-med td:first-child{border-left:3px solid var(--amber)}
  .priority-row-low td:first-child{border-left:3px solid var(--green)}

  .text-sm{font-size:12.5px}.text-xs{font-size:11.5px}.text-muted{color:var(--fg3)}

  /* Footer */
  .footer{background:var(--navy);color:#6880a8;padding:28px 0;text-align:center;font-size:13px;margin-top:60px}
  .footer strong{color:#94b0d4}
</style>
</head>
<body>

<!-- HERO -->
<div class="hero">
  <div class="container">
    <div class="hero-badge"><span class="dot"></span> MeetExec &mdash; AI Meeting Summary</div>
    <h1>{{MEETING_TITLE}}</h1>
    <p class="subtitle">{{MEETING_SUBTITLE}}</p>
    <div class="hero-meta">
      <span class="meta-item">&#128197; <strong>Date:</strong>&nbsp;{{MEETING_DATE}}</span>
      <span class="meta-item">&#128101; <strong>Attendees:</strong>&nbsp;{{ATTENDEE_COUNT}}</span>
      <span class="meta-item">&#9989; <strong>Tasks:</strong>&nbsp;{{TOTAL_TASKS}}</span>
      <span class="meta-item">&#127919; <strong>Confidence:</strong>&nbsp;{{AVG_CONFIDENCE}}</span>
    </div>
  </div>
</div>

<!-- TOC -->
<div class="container">
<nav class="toc">
  <h3>Contents</h3>
  <ol>
    <li><a href="#ai-summary">AI Summary</a></li>
    <li><a href="#meeting-stats">Meeting Stats</a></li>
    <li><a href="#processing-pipeline">Processing Pipeline</a></li>
    <li><a href="#key-decisions">Key Decisions</a></li>
    <li><a href="#action-items">Action Items</a></li>
    <li><a href="#tasks-table">Full Task Table</a></li>
    <li><a href="#attendees">Attendees</a></li>
    <li><a href="#transcript">Transcript Highlights</a></li>
    <li><a href="#next-steps">Next Steps</a></li>
  </ol>
</nav>
</div>

<div class="container content">

<!-- 1. AI SUMMARY -->
<h2 id="ai-summary"><span class="section-num">1</span> AI Summary</h2>
<p>{{AI_SUMMARY_PARAGRAPH}}</p>
<div class="callout info">
  <span class="callout-icon">&#10024;</span>
  <div><strong>Key outcome:</strong> {{KEY_OUTCOME_ONE_LINE}}</div>
</div>

<!-- 2. MEETING STATS -->
<h2 id="meeting-stats"><span class="section-num">2</span> Meeting Stats</h2>
<div class="stat-row">
  <div class="stat-card"><div class="stat-num">{{TOTAL_TASKS}}</div><div class="stat-label">Total Tasks</div></div>
  <div class="stat-card green-stat"><div class="stat-num">{{TASKS_APPROVED}}</div><div class="stat-label">Approved</div></div>
  <div class="stat-card amber-stat"><div class="stat-num">{{TASKS_PENDING}}</div><div class="stat-label">Pending Approval</div></div>
  <div class="stat-card rose-stat"><div class="stat-num">{{TASKS_BLOCKED}}</div><div class="stat-label">Blocked</div></div>
  <div class="stat-card purple-stat"><div class="stat-num">{{TASKS_DONE}}</div><div class="stat-label">Done</div></div>
  <div class="stat-card"><div class="stat-num">{{AVG_CONFIDENCE}}</div><div class="stat-label">Avg Confidence</div></div>
</div>

<!-- 3. PROCESSING PIPELINE -->
<h2 id="processing-pipeline"><span class="section-num">3</span> Processing Pipeline</h2>
<div class="grid-2">
  <div class="card" style="padding:0">
    <div class="pipeline">
      <div class="pipeline-step">
        <div class="pipeline-icon done">&#10003;</div>
        <div><div class="pipeline-label">Recording</div><div class="pipeline-sublabel">{{PIPELINE_RECORDING}}</div></div>
      </div>
      <div class="pipeline-step">
        <div class="pipeline-icon done">&#10003;</div>
        <div><div class="pipeline-label">Transcription</div><div class="pipeline-sublabel">{{PIPELINE_TRANSCRIPTION}}</div></div>
      </div>
      <div class="pipeline-step">
        <div class="pipeline-icon done">&#10003;</div>
        <div><div class="pipeline-label">Speaker ID</div><div class="pipeline-sublabel">{{PIPELINE_SPEAKER_ID}}</div></div>
      </div>
      <div class="pipeline-step">
        <div class="pipeline-icon done">&#10003;</div>
        <div><div class="pipeline-label">AI Task Extraction</div><div class="pipeline-sublabel">{{PIPELINE_EXTRACTION}}</div></div>
      </div>
      <div class="pipeline-step">
        <div class="pipeline-icon {{PIPELINE_EMAIL_CLASS}}">{{PIPELINE_EMAIL_ICON}}</div>
        <div><div class="pipeline-label">Emails Sent</div><div class="pipeline-sublabel">{{PIPELINE_EMAIL}}</div></div>
      </div>
    </div>
  </div>
  <div class="card">
    <h4>Task Breakdown</h4>
    <table>
      <tr><th>Metric</th><th>Value</th></tr>
      <tr><td>Total tasks</td><td><strong>{{TOTAL_TASKS}}</strong></td></tr>
      <tr><td>Pending approval</td><td><span class="tag" style="background:var(--purple-light);color:#3a1880">{{TASKS_PENDING}}</span></td></tr>
      <tr><td>Done</td><td><span class="tag green">{{TASKS_DONE}}</span></td></tr>
      <tr><td>Blocked</td><td><span class="tag rose">{{TASKS_BLOCKED}}</span></td></tr>
      <tr><td>Overdue</td><td><span class="tag amber">{{TASKS_OVERDUE}}</span></td></tr>
    </table>
  </div>
</div>

<!-- 4. KEY DECISIONS -->
<h2 id="key-decisions"><span class="section-num">4</span> Key Decisions</h2>
<p>The following decisions were made during this meeting.</p>
{{DECISIONS_HTML}}

<!-- 5. ACTION ITEMS -->
<h2 id="action-items"><span class="section-num">5</span> Action Items</h2>
<p>{{TOTAL_TASKS}} action items were extracted by AI from this meeting.</p>
{{TASKS_PENDING_CALLOUT}}
<div class="card" style="padding:0 22px">
  {{TASK_ITEMS_HTML}}
</div>

<!-- 6. FULL TASK TABLE -->
<h2 id="tasks-table"><span class="section-num">6</span> Full Task Table</h2>
<table>
  <tr>
    <th>#</th><th>Task</th><th>Assignee</th><th>Due Date</th><th>Priority</th><th>Confidence</th><th>Status</th>
  </tr>
  {{TASK_ROWS_HTML}}
</table>

<!-- 7. ATTENDEES -->
<h2 id="attendees"><span class="section-num">7</span> Attendees</h2>
<div class="grid-2">
  <div class="card" style="padding:0 22px">
    {{ATTENDEE_ROWS_HTML}}
  </div>
  <div class="card">
    <h4>Task Assignment</h4>
    <table>
      <tr><th>Attendee</th><th>Email</th><th>Tasks</th></tr>
      {{ATTENDEE_TASK_ROWS_HTML}}
    </table>
  </div>
</div>

<!-- 8. TRANSCRIPT HIGHLIGHTS -->
<h2 id="transcript"><span class="section-num">8</span> Transcript Highlights</h2>
<p>Key moments from the meeting transcript.</p>
<div class="card" style="padding:4px 22px">
  {{TRANSCRIPT_HTML}}
</div>

<!-- 9. NEXT STEPS -->
<h2 id="next-steps"><span class="section-num">9</span> Next Steps</h2>
<div class="section-card">
  <div class="section-header" style="background:linear-gradient(135deg,#0f1220,#1a2050);">
    <div class="section-icon">&#128197;</div>
    <div>
      <div class="section-title">Post-Meeting Action Plan</div>
      <div class="section-sub">Complete these steps to close out this meeting</div>
    </div>
  </div>
  <div class="section-body">
    <div class="section-cols">
      <div class="section-col">
        <div class="section-col-title">Immediate (Today)</div>
        {{NEXT_IMMEDIATE_HTML}}
      </div>
      <div class="section-col">
        <div class="section-col-title">This Week</div>
        {{NEXT_WEEK_HTML}}
      </div>
      <div class="section-col">
        <div class="section-col-title">Follow-up Required</div>
        {{FOLLOWUP_HTML}}
      </div>
    </div>
  </div>
</div>
<div class="callout success">
  <span class="callout-icon">&#9989;</span>
  <div><strong>Emails ready to send.</strong> Once all tasks are approved, click <strong>Send Emails</strong> in the MeetExec dashboard to notify each assignee.</div>
</div>
<h3>Meeting Deliverables</h3>
<div class="deliverables">{{DELIVERABLES_HTML}}</div>

</div><!-- /container -->

<!-- FOOTER -->
<div class="footer">
  <div class="container">
    <strong>MeetExec &mdash; AI Meeting Execution Platform</strong><br>
    Meeting: {{MEETING_TITLE}} &nbsp;&middot;&nbsp; {{MEETING_DATE}} &nbsp;&middot;&nbsp; Generated by MeetExec AI<br>
    <span style="font-size:12px;opacity:.6;margin-top:8px;display:block;">&copy; {{CURRENT_YEAR}} MeetExec. All rights reserved. This document is auto-generated and confidential.</span>
  </div>
</div>

</body>
</html>"""


# ── Avatar colours (cycle) ─────────────────────────────────────────────────────
_AVATAR_COLORS = ["#2a5bd7", "#0a8f6e", "#c97a00", "#6633cc", "#d04f1a", "#0a7a8a"]

# ── Decision header gradients ─────────────────────────────────────────────────
_DEC_GRADIENTS = [
    "linear-gradient(135deg,#0f2a6a,#1a4aaa)",
    "linear-gradient(135deg,#0a5040,#0a8060)",
    "linear-gradient(135deg,#6a3000,#a85010)",
]
_DEC_ICONS = ["&#128309;", "&#128994;", "&#128993;"]
_DEC_TAG_CLASSES = ["blue", "green", "amber"]
_DEC_BLOCK_STYLES = [
    "",
    "border-left-color:var(--green);background:#f0fdf8;",
    "border-left-color:var(--amber);background:#fffcf0;",
]


# ── Helpers ────────────────────────────────────────────────────────────────────


def _h(text: Any) -> str:
    """HTML-escape a value (convert to str first)."""
    return html.escape(str(text or ""))


def _pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{round(value * 100)}%"


def _status_class(status: str) -> str:
    mapping = {
        "approved": "approved",
        "active": "approved",
        "done": "approved",
        "pending_approval": "pending",
        "needs_confirmation": "confirm",
        "blocked": "blocked",
    }
    return mapping.get(status, "pending")


def _status_label(status: str) -> str:
    return status.replace("_", " ").title()


def _priority_class(priority: str | None) -> str:
    mapping = {"High": "high", "Medium": "medium", "Low": "low"}
    return mapping.get(priority or "Medium", "medium")


def _initials(name: str | None, email: str) -> str:
    if name:
        parts = name.strip().split()
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return parts[0][:2].upper()
    return email[:2].upper()


# ── Section builders ──────────────────────────────────────────────────────────


def _build_decisions_html(decisions: list[dict]) -> str:
    if not decisions:
        return '<div class="callout info"><span class="callout-icon">&#8505;</span><div>No decisions were recorded for this meeting.</div></div>'

    parts = []
    for i, dec in enumerate(decisions[:3]):
        gradient = _DEC_GRADIENTS[i % len(_DEC_GRADIENTS)]
        icon = _DEC_ICONS[i % len(_DEC_ICONS)]
        tag_cls = _DEC_TAG_CLASSES[i % len(_DEC_TAG_CLASSES)]
        block_style = _DEC_BLOCK_STYLES[i % len(_DEC_BLOCK_STYLES)]
        priority = _h(dec.get("priority", "Medium"))
        parts.append(
            f"""
<div class="section-card">
  <div class="section-header" style="background:{gradient};">
    <div class="section-icon">{icon}</div>
    <div>
      <div class="section-title">Decision {i+1}: {_h(dec.get('title',''))}</div>
      <div class="section-sub">{_h(dec.get('category',''))}</div>
    </div>
    <span class="tag {tag_cls}" style="margin-left:auto;flex-shrink:0;">{priority}</span>
  </div>
  <div class="section-body">
    <div class="context-box"><strong>Context:</strong> {_h(dec.get('context',''))}</div>
    <div class="section-cols-2">
      <div class="section-col">
        <div class="section-col-title">What was decided</div>
        <div class="decision-block" style="{block_style}">
          {_h(dec.get('what',''))}
          <div class="decision-meta">
            <span>&#129309; Proposed by: <strong>{_h(dec.get('proposed_by',''))}</strong></span>
            <span>&#9989; Agreed by: <strong>{_h(dec.get('agreed_by',''))}</strong></span>
          </div>
        </div>
      </div>
      <div class="section-col">
        <div class="section-col-title">Impact &amp; next action</div>
        <div class="row-item">
          <div class="row-dot" style="background:var(--accent)"></div>
          <div>{_h(dec.get('impact',''))}</div>
        </div>
        <div class="row-item">
          <div class="row-dot" style="background:var(--green)"></div>
          <div>{_h(dec.get('next_action',''))}</div>
        </div>
      </div>
    </div>
  </div>
</div>"""
        )
    return "\n".join(parts)


def _build_task_items_html(tasks: list[dict]) -> str:
    if not tasks:
        return '<p class="text-muted" style="padding:16px 0">No tasks extracted.</p>'
    parts = []
    for i, t in enumerate(tasks[:10]):
        pclass = _priority_class(t.get("priority"))
        sclass = _status_class(t.get("status", ""))
        slabel = _status_label(t.get("status", ""))
        conf_pct = _pct(t.get("confidence"))
        conf_w = (
            f"{round((t.get('confidence') or 0) * 100)}%"
            if t.get("confidence")
            else "0%"
        )
        parts.append(
            f"""
  <div class="task-item">
    <div class="task-num">{i+1}</div>
    <div class="task-content">
      <div class="task-title">{_h(t.get('description',''))}</div>
      <div class="task-detail">&#128100; {_h(t.get('assignee_email','Unassigned'))} &nbsp;&middot;&nbsp; &#128197; Due: {_h(t.get('due_date','TBD'))}</div>
      <div class="task-badges">
        <span class="priority-{pclass}">{_h(t.get('priority','Medium'))}</span>
        <span class="status-badge status-{sclass}">{_h(slabel)}</span>
        <div class="confidence-wrap">
          <div class="confidence-bar"><div class="confidence-fill" style="width:{conf_w}"></div></div>
          <span class="confidence-label">{conf_pct}</span>
        </div>
      </div>
    </div>
  </div>"""
        )
    return "\n".join(parts)


def _build_task_rows_html(tasks: list[dict]) -> str:
    if not tasks:
        return '<tr><td colspan="7" style="text-align:center;color:#aaa">No tasks</td></tr>'
    parts = []
    for i, t in enumerate(tasks[:20]):
        pclass = _priority_class(t.get("priority"))
        sclass = _status_class(t.get("status", ""))
        slabel = _status_label(t.get("status", ""))
        row_class = {
            "high": "priority-row-high",
            "medium": "priority-row-med",
            "low": "priority-row-low",
        }.get(pclass, "priority-row-med")
        conf_w = f"{round((t.get('confidence') or 0) * 100)}%"
        conf_pct = _pct(t.get("confidence"))
        parts.append(
            f"""
  <tr class="{row_class}">
    <td>{i+1}</td>
    <td>{_h(t.get('description',''))}</td>
    <td>{_h(t.get('assignee_email','Unassigned'))}</td>
    <td>{_h(t.get('due_date','—'))}</td>
    <td><span class="priority-{pclass}">{_h(t.get('priority','Medium'))}</span></td>
    <td>
      <div class="confidence-wrap">
        <div class="confidence-bar"><div class="confidence-fill" style="width:{conf_w}"></div></div>
        <span class="confidence-label">{conf_pct}</span>
      </div>
    </td>
    <td><span class="status-badge status-{sclass}">{_h(slabel)}</span></td>
  </tr>"""
        )
    return "\n".join(parts)


def _build_attendee_rows_html(attendees: list[dict]) -> str:
    if not attendees:
        return '<p class="text-muted" style="padding:12px 0">No attendees recorded.</p>'
    parts = []
    for i, a in enumerate(attendees):
        color = _AVATAR_COLORS[i % len(_AVATAR_COLORS)]
        initials = _initials(a.get("name"), a.get("email", "??"))
        parts.append(
            f"""
  <div class="attendee-row">
    <div class="avatar" style="background:{color}">{_h(initials)}</div>
    <div class="attendee-info">
      <div class="attendee-name">{_h(a.get('name') or a.get('email',''))}</div>
      <div class="attendee-email">{_h(a.get('email',''))}</div>
    </div>
    <span class="tag gray">Attendee</span>
  </div>"""
        )
    return "\n".join(parts)


def _build_attendee_task_rows(attendees: list[dict], tasks: list[dict]) -> str:
    if not attendees:
        return '<tr><td colspan="3" style="color:#aaa">No attendees</td></tr>'
    parts = []
    for a in attendees:
        email = a.get("email", "")
        task_count = sum(1 for t in tasks if t.get("assignee_email") == email)
        parts.append(
            f"<tr><td>{_h(a.get('name',''))}</td><td>{_h(email)}</td><td>{task_count}</td></tr>"
        )
    return "\n".join(parts)


def _build_transcript_html(highlights: list[dict]) -> str:
    if not highlights:
        return (
            '<p class="text-muted" style="padding:12px 0">No transcript available.</p>'
        )
    parts = []
    for h_item in highlights:
        parts.append(
            f"""
  <div class="transcript-segment">
    <div class="transcript-meta">
      <span class="transcript-speaker">{_h(h_item.get('speaker',''))}</span>
      <span class="transcript-time">{_h(h_item.get('timestamp',''))}</span>
    </div>
    <div class="transcript-text">{_h(h_item.get('text',''))}</div>
  </div>"""
        )
    return "\n".join(parts)


def _build_step_items_html(steps: list[str], color: str) -> str:
    parts = []
    for i, step in enumerate(steps[:3]):
        parts.append(
            f"""
  <div class="row-item">
    <div class="row-num" style="background:{color}">{i+1}</div>
    <div>{_h(step)}</div>
  </div>"""
        )
    return (
        "\n".join(parts)
        if parts
        else '<div class="row-item"><div class="row-dot" style="background:#ccc"></div><div>No items</div></div>'
    )


def _build_followup_html(items: list[str]) -> str:
    parts = []
    for item in items[:3]:
        parts.append(
            f"""
  <div class="row-item">
    <div class="row-dot" style="background:var(--purple)"></div>
    <div>{_h(item)}</div>
  </div>"""
        )
    return (
        "\n".join(parts)
        if parts
        else '<div class="row-item"><div class="row-dot" style="background:#ccc"></div><div>No follow-ups</div></div>'
    )


def _build_deliverables_html(deliverables: list[str]) -> str:
    return (
        "".join(f'<span class="deliverable">{_h(d)}</span>' for d in deliverables[:5])
        or '<span class="deliverable">See task list above</span>'
    )


# ── Main builder ───────────────────────────────────────────────────────────────


def build_report_html(
    meeting: dict,
    tasks: list[dict],
    attendees: list[dict],
    gpt_data: dict,
) -> str:
    """Fill the HTML template with meeting data and GPT-generated prose.

    Args:
        meeting:   Meeting metadata dict (title, status, created_at, etc.)
        tasks:     List of task dicts (description, status, priority, etc.)
        attendees: List of attendee dicts (name, email)
        gpt_data:  JSON dict returned by GPT-4.1 summary call
    """
    # ── Aggregate stats ────────────────────────────────────────────────────────
    total_tasks = len(tasks)
    approved_cnt = sum(1 for t in tasks if t.get("status") in ("approved", "active"))
    pending_cnt = sum(
        1
        for t in tasks
        if t.get("status") in ("pending_approval", "needs_confirmation")
    )
    blocked_cnt = sum(1 for t in tasks if t.get("status") == "blocked")
    done_cnt = sum(1 for t in tasks if t.get("status") == "done")
    overdue_cnt = sum(1 for t in tasks if t.get("is_overdue", False))
    avg_conf = (
        sum(t.get("confidence", 0) or 0 for t in tasks) / total_tasks
        if total_tasks
        else 0
    )

    # ── Pipeline status ────────────────────────────────────────────────────────
    pipeline = gpt_data.get("pipeline_status", {})
    email_dispatched = meeting.get("status") in ("active", "completed")
    email_cls = "done" if email_dispatched else "pending"
    email_icon = "&#10003;" if email_dispatched else "&#9675;"

    # ── Next steps ─────────────────────────────────────────────────────────────
    next_steps = gpt_data.get("next_steps", {})

    # ── Meeting date ───────────────────────────────────────────────────────────
    raw_date = meeting.get("created_at", "")
    try:
        meeting_date = datetime.fromisoformat(
            str(raw_date).replace("Z", "+00:00")
        ).strftime("%B %d, %Y")
    except Exception:
        meeting_date = str(raw_date)[:10] if raw_date else "—"

    # ── Pending callout ────────────────────────────────────────────────────────
    if pending_cnt > 0:
        tasks_pending_callout = (
            f'<div class="callout warn"><span class="callout-icon">&#9888;</span>'
            f"<div><strong>{pending_cnt} task(s) need approval.</strong> "
            f"Review below and approve before sending emails.</div></div>"
        )
    else:
        tasks_pending_callout = (
            '<div class="callout success"><span class="callout-icon">&#9989;</span>'
            "<div>All tasks have been approved.</div></div>"
        )

    result = _TEMPLATE
    replacements = {
        "MEETING_TITLE": _h(meeting.get("title", "Meeting")),
        "MEETING_SUBTITLE": _h(gpt_data.get("meeting_subtitle", "")),
        "MEETING_DATE": _h(meeting_date),
        "ATTENDEE_COUNT": str(len(attendees)),
        "TOTAL_TASKS": str(total_tasks),
        "AVG_CONFIDENCE": _pct(avg_conf) if total_tasks else "—",
        "TASKS_APPROVED": str(approved_cnt),
        "TASKS_PENDING": str(pending_cnt),
        "TASKS_BLOCKED": str(blocked_cnt),
        "TASKS_DONE": str(done_cnt),
        "TASKS_OVERDUE": str(overdue_cnt),
        "AI_SUMMARY_PARAGRAPH": _h(gpt_data.get("ai_summary_paragraph", "")),
        "KEY_OUTCOME_ONE_LINE": _h(gpt_data.get("key_outcome_one_line", "")),
        "PIPELINE_RECORDING": _h(pipeline.get("recording", "Completed")),
        "PIPELINE_TRANSCRIPTION": _h(pipeline.get("transcription", "Completed")),
        "PIPELINE_SPEAKER_ID": _h(pipeline.get("speaker_id", "Completed")),
        "PIPELINE_EXTRACTION": _h(pipeline.get("extraction", "Completed")),
        "PIPELINE_EMAIL": _h(pipeline.get("email", "Not yet dispatched")),
        "PIPELINE_EMAIL_CLASS": email_cls,
        "PIPELINE_EMAIL_ICON": email_icon,
        "DECISIONS_HTML": _build_decisions_html(gpt_data.get("enriched_decisions", [])),
        "TASKS_PENDING_CALLOUT": tasks_pending_callout,
        "TASK_ITEMS_HTML": _build_task_items_html(tasks),
        "TASK_ROWS_HTML": _build_task_rows_html(tasks),
        "ATTENDEE_ROWS_HTML": _build_attendee_rows_html(attendees),
        "ATTENDEE_TASK_ROWS_HTML": _build_attendee_task_rows(attendees, tasks),
        "TRANSCRIPT_HTML": _build_transcript_html(
            gpt_data.get("transcript_highlights", [])
        ),
        "NEXT_IMMEDIATE_HTML": _build_step_items_html(
            next_steps.get("immediate", []), "#c92626"
        ),
        "NEXT_WEEK_HTML": _build_step_items_html(
            next_steps.get("this_week", []), "#c97a00"
        ),
        "FOLLOWUP_HTML": _build_followup_html(next_steps.get("follow_ups", [])),
        "DELIVERABLES_HTML": _build_deliverables_html(gpt_data.get("deliverables", [])),
        "CURRENT_YEAR": str(datetime.now().year),
    }

    for key, value in replacements.items():
        result = result.replace(f"{{{{{key}}}}}", value)

    return result
