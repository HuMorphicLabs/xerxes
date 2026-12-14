import { z } from "zod";

export const RobotStateSchema = z.enum([
  "OFFLINE",
  "CONNECTED",
  "DISARMED",
  "ARMED",
  "EXECUTING",
  "STOPPING",
  "FAULT",
]);

export type RobotState = z.infer<typeof RobotStateSchema>;

export const JointSnapshotSchema = z.object({
  name: z.string(),
  group: z.string(),
  index: z.number(),
  axis: z.string(),
  commanded_deg: z.number().nullable(),
  measured_deg: z.number().nullable(),
  estimated_deg: z.number().nullable(),
  feedback_available: z.boolean(),
  calibrated: z.boolean(),
  limits_deg: z.tuple([z.number(), z.number()]).nullable(),
  servo_channel: z.number().nullable(),
  simulated: z.boolean(),
});

export type JointSnapshot = z.infer<typeof JointSnapshotSchema>;

export const ImuSampleSchema = z.object({
  available: z.boolean(),
  simulated: z.boolean(),
  roll_deg: z.number().nullable(),
  pitch_deg: z.number().nullable(),
  yaw_deg: z.number().nullable(),
});

export type ImuSample = z.infer<typeof ImuSampleSchema>;

export const TelemetryFrameSchema = z.object({
  type: z.literal("telemetry"),
  protocol_version: z.string(),
  sequence: z.number(),
  timestamp_utc: z.string(),
  profile: z.string(),
  backend: z.string(),
  simulated: z.boolean(),
  robot_state: RobotStateSchema,
  joints: z.array(JointSnapshotSchema),
  imu: ImuSampleSchema,
});

export type TelemetryFrame = z.infer<typeof TelemetryFrameSchema>;

export const StatusResponseSchema = z.object({
  robot_name: z.string(),
  robot_model: z.string(),
  profile: z.string(),
  backend: z.string(),
  robot_state: RobotStateSchema,
  armed: z.boolean(),
  simulated: z.boolean(),
  calibrated: z.boolean(),
  physical_hardware_allowed: z.boolean(),
  fault_reason: z.string().nullable().optional(),
  uptime_s: z.number(),
  dof_total: z.number(),
});

export type StatusResponse = z.infer<typeof StatusResponseSchema>;

export interface LogEntry {
  sequence: number;
  timestamp_utc: string;
  level: string;
  logger: string;
  event: string;
}

export interface EventEntry {
  sequence: number;
  timestamp_utc: string;
  category: string;
  severity: string;
  message: string;
}
