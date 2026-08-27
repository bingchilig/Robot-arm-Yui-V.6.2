#include <Servo.h>

// MG90S 6-axis master/follower controller with structured telemetry.
// This firmware preserves the existing master-potentiometer -> follower-servo
// mapping, and adds a Python bridge mode for recording and inference.

const int JOINT_COUNT = 6;

const int potPins[JOINT_COUNT] = {A0, A1, A2, A3, A4, A5};

// Same joint order as the existing working teleoperation sketch.
const int servoPins[JOINT_COUNT] = {
  10,  // J1
  5,   // J2
  6,   // J3
  9,   // J4
  3,   // J5
  11   // J6
};

Servo servos[JOINT_COUNT];

// Potentiometer calibration from the existing teleoperation sketch.
const int potMin[JOINT_COUNT] = {0, 2, 0, 0, 0, 0};
const int potMax[JOINT_COUNT] = {1002, 990, 1017, 1022, 1022, 1022};

const int servoMin[JOINT_COUNT] = {0, 0, 0, 0, 0, 0};
const int servoMax[JOINT_COUNT] = {180, 180, 180, 180, 180, 180};

const bool normalDirection[JOINT_COUNT] = {
  false,  // J1
  true,   // J2
  false,  // J3
  false,  // J4
  false,  // J5
  false   // J6
};

const float FILTER_ALPHA = 0.10;
const int SERVO_DEADBAND = 3;
const int ENDPOINT_SNAP = 10;
const unsigned long SERVO_UPDATE_INTERVAL = 20;
const unsigned long TELEMETRY_INTERVAL = 50;

// J6 gripper: use 20 deg as the normal contact angle, then command 0 deg only
// at the master's final endpoint to create holding preload.
const int GRIPPER_JOINT = 5;
const int GRIPPER_CONTACT_ANGLE = 20;

// User-defined home pose captured from the working robot setup.
const int HOME_POSE[JOINT_COUNT] = {85, 98, 180, 180, 92, 0};

enum ControlMode {
  MODE_TELEOP,
  MODE_SERIAL
};

ControlMode controlMode = MODE_TELEOP;

int rawPot[JOINT_COUNT];
float filteredPot[JOINT_COUNT];
int currentServoAngle[JOINT_COUNT];
int targetServoAngle[JOINT_COUNT];

unsigned long lastServoUpdate = 0;
unsigned long lastTelemetry = 0;

bool emergencyStop = false;

char serialLine[96];
int serialLineLength = 0;

int readPotStable(int joint) {
  const int SAMPLE_COUNT = 7;
  int values[SAMPLE_COUNT];
  int pin = potPins[joint];

  analogRead(pin);
  delayMicroseconds(100);

  for (int i = 0; i < SAMPLE_COUNT; i++) {
    values[i] = analogRead(pin);
    delayMicroseconds(100);
  }

  for (int i = 0; i < SAMPLE_COUNT - 1; i++) {
    for (int j = i + 1; j < SAMPLE_COUNT; j++) {
      if (values[j] < values[i]) {
        int temp = values[i];
        values[i] = values[j];
        values[j] = temp;
      }
    }
  }

  int value = values[SAMPLE_COUNT / 2];
  return constrain(value, potMin[joint], potMax[joint]);
}

int potToServo(int joint, int potValue) {
  if (potValue <= potMin[joint] + ENDPOINT_SNAP) {
    return normalDirection[joint] ? servoMin[joint] : servoMax[joint];
  }
  if (potValue >= potMax[joint] - ENDPOINT_SNAP) {
    return normalDirection[joint] ? servoMax[joint] : servoMin[joint];
  }

  int angle;
  int mappedServoMin = joint == GRIPPER_JOINT ? GRIPPER_CONTACT_ANGLE : servoMin[joint];
  if (normalDirection[joint]) {
    angle = map(potValue, potMin[joint], potMax[joint], mappedServoMin, servoMax[joint]);
  } else {
    angle = map(potValue, potMin[joint], potMax[joint], servoMax[joint], mappedServoMin);
  }
  return constrain(angle, servoMin[joint], servoMax[joint]);
}

void attachAllServos() {
  for (int i = 0; i < JOINT_COUNT; i++) {
    servos[i].attach(servoPins[i]);
    servos[i].write(currentServoAngle[i]);
  }
}

void emergencyStopAll() {
  for (int i = 0; i < JOINT_COUNT; i++) {
    // Keep torque enabled and hold the last commanded pose.
    servos[i].write(currentServoAngle[i]);
  }
  emergencyStop = true;
  Serial.println("OK,ESTOP,HOLD");
}

void resumeAll() {
  for (int i = 0; i < JOINT_COUNT; i++) {
    if (!servos[i].attached()) {
      servos[i].attach(servoPins[i]);
    }
    servos[i].write(currentServoAngle[i]);
  }
  emergencyStop = false;
  Serial.println("OK,RESUME");
}

void moveHome() {
  for (int i = 0; i < JOINT_COUNT; i++) {
    currentServoAngle[i] = HOME_POSE[i];
    targetServoAngle[i] = HOME_POSE[i];
    if (!emergencyStop) {
      servos[i].write(currentServoAngle[i]);
    }
  }
  Serial.println("OK,HOME");
}

void updateMasterAction() {
  for (int i = 0; i < JOINT_COUNT; i++) {
    rawPot[i] = readPotStable(i);
    filteredPot[i] = filteredPot[i] + FILTER_ALPHA * (rawPot[i] - filteredPot[i]);
    int filtered = (int)filteredPot[i];
    targetServoAngle[i] = potToServo(i, filtered);
  }
}

void applyTeleopTargets() {
  if (emergencyStop) {
    return;
  }

  for (int i = 0; i < JOINT_COUNT; i++) {
    bool atEndpoint =
      rawPot[i] <= potMin[i] + ENDPOINT_SNAP ||
      rawPot[i] >= potMax[i] - ENDPOINT_SNAP;

    if (
      atEndpoint ||
      abs(targetServoAngle[i] - currentServoAngle[i]) >= SERVO_DEADBAND
    ) {
      if (targetServoAngle[i] != currentServoAngle[i]) {
        currentServoAngle[i] = targetServoAngle[i];
        servos[i].write(currentServoAngle[i]);
      }
    }
  }
}

void applySerialCommand(int values[JOINT_COUNT]) {
  if (emergencyStop) {
    Serial.println("ERR,ESTOP_ACTIVE");
    return;
  }

  for (int i = 0; i < JOINT_COUNT; i++) {
    int angle = constrain(values[i], servoMin[i], servoMax[i]);
    currentServoAngle[i] = angle;
    servos[i].write(currentServoAngle[i]);
  }
  Serial.println("OK,CMD");
}

void printTelemetry() {
  Serial.print("TEL,");
  Serial.print(millis());
  Serial.print(",");
  Serial.print(controlMode == MODE_TELEOP ? "TELEOP" : "SERIAL");
  Serial.print(",");
  Serial.print(emergencyStop ? 1 : 0);

  for (int i = 0; i < JOINT_COUNT; i++) {
    Serial.print(",");
    Serial.print(rawPot[i]);
  }
  for (int i = 0; i < JOINT_COUNT; i++) {
    Serial.print(",");
    Serial.print(currentServoAngle[i]);
  }
  for (int i = 0; i < JOINT_COUNT; i++) {
    Serial.print(",");
    Serial.print(targetServoAngle[i]);
  }
  Serial.println();
}

void printStatus() {
  Serial.println("STATUS");
  for (int i = 0; i < JOINT_COUNT; i++) {
    Serial.print("J");
    Serial.print(i + 1);
    Serial.print(" POT=");
    Serial.print(rawPot[i]);
    Serial.print(" STATE=");
    Serial.print(currentServoAngle[i]);
    Serial.print(" ACTION=");
    Serial.println(targetServoAngle[i]);
  }
}

bool startsWith(const char *line, const char *prefix) {
  while (*prefix) {
    if (*line++ != *prefix++) {
      return false;
    }
  }
  return true;
}

void handleCommand(char *line) {
  while (*line == ' ') {
    line++;
  }

  if (startsWith(line, "MODE TELEOP")) {
    controlMode = MODE_TELEOP;
    Serial.println("OK,MODE,TELEOP");
    return;
  }

  if (startsWith(line, "MODE SERIAL")) {
    controlMode = MODE_SERIAL;
    Serial.println("OK,MODE,SERIAL");
    return;
  }

  if (startsWith(line, "CMD ")) {
    int values[JOINT_COUNT];
    char *p = line + 4;
    for (int i = 0; i < JOINT_COUNT; i++) {
      values[i] = atoi(p);
      while (*p && *p != ',') {
        p++;
      }
      if (*p == ',') {
        p++;
      }
    }
    applySerialCommand(values);
    return;
  }

  if (startsWith(line, "HOME")) {
    moveHome();
    return;
  }

  if (startsWith(line, "ESTOP")) {
    emergencyStopAll();
    return;
  }

  if (startsWith(line, "RESUME")) {
    resumeAll();
    return;
  }

  if (startsWith(line, "P")) {
    printStatus();
    return;
  }

  Serial.println("ERR,UNKNOWN_COMMAND");
}

void processSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == ' ' && serialLineLength == 0) {
      emergencyStopAll();
      serialLineLength = 0;
      return;
    }

    if (c == '\n' || c == '\r') {
      if (serialLineLength == 0) {
        if (emergencyStop) {
          resumeAll();
        }
        continue;
      }
      serialLine[serialLineLength] = '\0';
      handleCommand(serialLine);
      serialLineLength = 0;
      continue;
    }

    if (serialLineLength < (int)sizeof(serialLine) - 1) {
      serialLine[serialLineLength++] = c;
    } else {
      serialLineLength = 0;
      Serial.println("ERR,COMMAND_TOO_LONG");
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);

  for (int i = 0; i < JOINT_COUNT; i++) {
    rawPot[i] = readPotStable(i);
    filteredPot[i] = rawPot[i];
    targetServoAngle[i] = potToServo(i, rawPot[i]);
    currentServoAngle[i] = targetServoAngle[i];
  }

  attachAllServos();

  Serial.println("HELLO,MG90S_MASTER_FOLLOWER,TELEMETRY_V1");
  Serial.println("OK,READY");
}

void loop() {
  processSerial();

  if (millis() - lastServoUpdate >= SERVO_UPDATE_INTERVAL) {
    lastServoUpdate = millis();
    updateMasterAction();
    if (controlMode == MODE_TELEOP) {
      applyTeleopTargets();
    }
  }

  if (millis() - lastTelemetry >= TELEMETRY_INTERVAL) {
    lastTelemetry = millis();
    printTelemetry();
  }
}
