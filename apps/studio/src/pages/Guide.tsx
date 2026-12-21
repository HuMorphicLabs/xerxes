import { useState } from "react";
import "./studio.css";
export function Guide() {
  const [query, search] = useState("");
  const [expanded, expand] = useState(false);
  const topics = [
    [
      "Connect the LSC-24CH",
      "Start the desktop runtime. Open Connection, select Hiwonder USB HID 0483:5750 or a serial adapter and confirm Connect LSC-24CH. Serial discovery lists all adapters. The open port does not verify controller identity. Check the port against your USB adapter. Disconnect returns to offline. Stop and disarm before changing modes. Connection settings last for this runtime session.",
    ],
    [
      "Create your first motion",
      "Open Motion Studio and click New. Name your motion. Choose a joint and move the slider to include it in the current frame. The asterisk marks included joints. Zero means its measured Excel T-pose. Negative offsets decrease the servo angle, positive offsets increase it. Read the endpoint labels from the robot's perspective.",
      "Walking swing uses channels 1 and 4. Side lift uses 2 and 5, with T-pose at 2060 and 1620 µs respectively. Elbows use 3 and 6. Arm Home loads the six hand.py targets over 1500 ms. For any Webots action, use Copy arm motion to make an editable six-joint timeline. Check the limit warnings and preview it before sending. Other joints hold their last command. Choose a joint and click Single-joint exercise to create a neutral, reach and return draft. Or create a wave manually. Set T-pose for frame 1. Duplicate the frame, choose left_elbow_pitch and enter +30°. Set 600 ms. Duplicate again and return the elbow to 0°. Play preview and orbit the model. Click a diamond to revise a frame. Duplicate inserts immediately after the selected frame. Earlier and Later reorder frames. Delete removes that frame. Remove joint leaves that joint at its last commanded position.",
      "Duration is the time to reach the selected pose, from 100 to 30000 ms. Longer durations reduce average speed. The 3D preview starts at the T-pose. Click a joint marker to edit it. Drag to orbit and use the wheel to zoom. Unspecified joints keep their last targets. Smooth and linear affect the preview. The LSC receives one synchronized timed command per frame. Preview pause and rewind only affect the animation.",
    ],
    [
      "Save, import and share",
      "Save stores a named motion in this browser. Save under another name to make a copy. Export downloads version 1 JSON. Import opens it for editing. Use Recover old timeline to convert a previous absolute-angle recording. Save before changing pages or loading another action. Maximum 100 frames. Webots actions are sampled simulation poses in model degrees. Their root motion, contact checks and balance feedback require Webots. They stay preview-only.",
    ],
    [
      "Calibrate and test one servo",
      "With motion disarmed, enter one unique LSC ID and provisional minimum, T-pose neutral and maximum pulse widths in microseconds. Check Verified only after confirming wiring and anchors. Save writes the local runtime configuration. Editing a channel or pulse clears verification.",
      "Select Test before saving. Confirm the channel and pulse for a single one-second move. Start at neutral and adjust Test in small increments. Check Verified after inspection and click Save row. Repeat for each actuator. Full motion arming requires all 22 rows verified. Support the robot and isolate the linkage before single-servo testing. The lower differential pair needs measured mix coefficients and travel limits for combined pitch and roll.",
    ],
    [
      "Run and stop",
      "Check connected channels in Motor selection, verify only those rows in Calibration and use Arm selected. Frames without selected targets keep their timing. Disarm before changing channels. Play on robot under the 3D preview sends validated joint targets with frame durations after confirmation. Simulated body rotation and preview easing cannot be sent to the LSC. Send frame commands only that frame. Physical operation requires a connected LSC, verified calibration and explicit arming. Stop cancels future frames. A buffered move may finish. Use the independent power cutoff for physical emergencies.",
    ],
    [
      "Overview and other sections",
      "Overview shows connection, joint telemetry and roll, pitch and yaw history. Performance cards show design targets. LSC positions are commanded targets without measured servo feedback. AI & Vision lets you train a temporary scene classifier with labeled camera frames. Click a joint to inspect it. The command dock provides stop controls. Locomotion, Sensors, Simulation, Diagnostics, Terminal and Settings may show reserved features depending on your runtime.",
    ],
  ];
  return (
    <div className="workbench">
      <header>
        <h1>Xerxes guide</h1>
        <input
          type="search"
          aria-label="Search guide"
          placeholder="Search guide"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <button onClick={() => expand(!expanded)}>
          {expanded ? "Collapse all" : "Expand all"}
        </button>
      </header>
      {!topics.some((topic) =>
        topic.join(" ").toLowerCase().includes(query.toLowerCase()),
      ) && <p>No matching guide topics</p>}
      {topics
        .filter((topic) =>
          topic.join(" ").toLowerCase().includes(query.toLowerCase()),
        )
        .map(([title, ...body]) => (
          <details
            open={expanded || !!query}
            className="panel"
            key={title + String(expanded) + String(!!query)}
          >
            <summary>{title}</summary>
            {body.map((p) => (
              <p key={p}>{p}</p>
            ))}
          </details>
        ))}
    </div>
  );
}
