#include <Servo.h>

// =====================================================
// 기본 설정
// =====================================================

const int JOINT_COUNT = 6;

// MASTER 가변저항
const int potPins[JOINT_COUNT] = {
  A0, A1, A2, A3, A4, A5
};

// FOLLOWER 실제 서보핀
const int servoPins[JOINT_COUNT] = {
  10,   // J1
  5,    // J2
  6,    // J3
  9,    // J4
  3,    // J5
  11    // J6
};

Servo servos[JOINT_COUNT];


// =====================================================
// 가변저항 캘리브레이션
// =====================================================

//             J1    J2    J3    J4    J5    J6
const int potMin[JOINT_COUNT] = {
  0,    2,     0,     0,     0,     0
};

const int potMax[JOINT_COUNT] = {
  1002, 990, 1017, 1022, 1022, 1022
};


// =====================================================
// 팔로워 서보 범위
// =====================================================

const int servoMin[JOINT_COUNT] = {
  0, 0, 0, 0, 0, 0
};

const int servoMax[JOINT_COUNT] = {
  180, 180, 180, 180, 180, 180
};


// =====================================================
// 방향
//
// true  = POT 증가 → Servo 각도 증가
// false = POT 증가 → Servo 각도 감소
// =====================================================

const bool normalDirection[JOINT_COUNT] = {
  false,   // J1
  true,    // J2
  false,   // J3
  false,   // J4
  false,   // J5
  false    // J6
};


// =====================================================
// ★ 지터링 억제 설정 ★
// =====================================================

// 작을수록 더 부드러움
// 너무 작으면 반응 느려짐
const float FILTER_ALPHA = 0.10;

// 3도 미만 변화는 무시
const int SERVO_DEADBAND = 3;

// 20ms마다 서보 명령
const unsigned long SERVO_UPDATE_INTERVAL = 20;

// 끝점 근처에서는 정확히 0/180으로 붙임
const int ENDPOINT_SNAP = 10;


// =====================================================
// 변수
// =====================================================

float filteredPot[JOINT_COUNT];

int currentServoAngle[JOINT_COUNT];

unsigned long lastServoUpdate = 0;

bool emergencyStop = false;


// =====================================================
// 가변저항 Median Filter
//
// 7번 측정한 뒤 가운데 값 사용
// 순간적인 ADC 노이즈 제거
// =====================================================

int readPotStable(int joint) {

  const int SAMPLE_COUNT = 7;

  int values[SAMPLE_COUNT];

  int pin = potPins[joint];


  // ADC 채널 변경 직후 첫 값 버림
  analogRead(pin);

  delayMicroseconds(100);


  // 7번 읽기
  for (int i = 0; i < SAMPLE_COUNT; i++) {

    values[i] = analogRead(pin);

    delayMicroseconds(100);
  }


  // 작은 값부터 정렬
  for (int i = 0; i < SAMPLE_COUNT - 1; i++) {

    for (int j = i + 1; j < SAMPLE_COUNT; j++) {

      if (values[j] < values[i]) {

        int temp = values[i];

        values[i] = values[j];

        values[j] = temp;
      }
    }
  }


  // 가운데 값
  int value = values[SAMPLE_COUNT / 2];


  value = constrain(
    value,
    potMin[joint],
    potMax[joint]
  );


  return value;
}


// =====================================================
// POT → SERVO 변환
// =====================================================

int potToServo(int joint, int potValue) {

  int angle;


  // 최소 끝점
  if (potValue <= potMin[joint] + ENDPOINT_SNAP) {

    if (normalDirection[joint]) {
      return servoMin[joint];
    }
    else {
      return servoMax[joint];
    }
  }


  // 최대 끝점
  if (potValue >= potMax[joint] - ENDPOINT_SNAP) {

    if (normalDirection[joint]) {
      return servoMax[joint];
    }
    else {
      return servoMin[joint];
    }
  }


  // 일반 Mapping
  if (normalDirection[joint]) {

    angle = map(
      potValue,
      potMin[joint],
      potMax[joint],
      servoMin[joint],
      servoMax[joint]
    );

  }

  else {

    angle = map(
      potValue,
      potMin[joint],
      potMax[joint],
      servoMax[joint],
      servoMin[joint]
    );

  }


  angle = constrain(
    angle,
    servoMin[joint],
    servoMax[joint]
  );


  return angle;
}


// =====================================================
// Emergency Stop
// =====================================================

void emergencyStopAll() {

  for (int i = 0; i < JOINT_COUNT; i++) {

    servos[i].detach();

  }


  emergencyStop = true;


  Serial.println();
  Serial.println("===== EMERGENCY STOP =====");
  Serial.println("ENTER = RESUME");
}


// =====================================================
// Resume
// =====================================================

void resumeAll() {

  for (int i = 0; i < JOINT_COUNT; i++) {

    int raw = readPotStable(i);

    filteredPot[i] = raw;

    currentServoAngle[i] =
      potToServo(i, raw);


    servos[i].attach(
      servoPins[i]
    );


    servos[i].write(
      currentServoAngle[i]
    );
  }


  emergencyStop = false;

  Serial.println("===== RESUME =====");
}


// =====================================================
// 상태 출력
// =====================================================

void printStatus() {

  Serial.println();
  Serial.println("==============================================");

  for (int i = 0; i < JOINT_COUNT; i++) {

    Serial.print("J");
    Serial.print(i + 1);

    Serial.print(" | POT = ");
    Serial.print((int)filteredPot[i]);

    Serial.print(" | SERVO = ");
    Serial.print(currentServoAngle[i]);

    Serial.println(" deg");
  }

  Serial.println("==============================================");
}


// =====================================================
// SETUP
// =====================================================

void setup() {

  Serial.begin(115200);

  delay(500);


  // 현재 마스터 위치 읽기
  for (int i = 0; i < JOINT_COUNT; i++) {

    int raw = readPotStable(i);

    filteredPot[i] = raw;

    currentServoAngle[i] =
      potToServo(i, raw);
  }


  // 서보 연결
  for (int i = 0; i < JOINT_COUNT; i++) {

    servos[i].attach(
      servoPins[i]
    );

    servos[i].write(
      currentServoAngle[i]
    );
  }


  Serial.println();
  Serial.println("===============================");
  Serial.println(" MASTER -> FOLLOWER TELEOP");
  Serial.println("===============================");
  Serial.println("JITTER FILTER : ON");
  Serial.println();
  Serial.println("P     = STATUS");
  Serial.println("SPACE = EMERGENCY STOP");
  Serial.println("ENTER = RESUME");
}


// =====================================================
// LOOP
// =====================================================

void loop() {

  // ---------------------------------------------------
  // Serial
  // ---------------------------------------------------

  if (Serial.available() > 0) {

    char command = Serial.read();


    if (command == ' ') {

      emergencyStopAll();

      return;
    }


    if (
      command == '\n' ||
      command == '\r'
    ) {

      if (emergencyStop) {

        resumeAll();
      }

      return;
    }


    if (
      command == 'P' ||
      command == 'p'
    ) {

      printStatus();
    }
  }


  if (emergencyStop) {

    return;
  }


  // ---------------------------------------------------
  // 20ms마다 제어
  // ---------------------------------------------------

  if (
    millis() - lastServoUpdate
    >= SERVO_UPDATE_INTERVAL
  ) {

    lastServoUpdate = millis();


    for (int i = 0; i < JOINT_COUNT; i++) {


      // ===============================================
      // 1. Median Filter로 ADC 읽기
      // ===============================================

      int rawPot =
        readPotStable(i);


      // ===============================================
      // 2. Low Pass Filter
      // ===============================================

      filteredPot[i] =
        filteredPot[i]
        +
        FILTER_ALPHA *
        (
          rawPot -
          filteredPot[i]
        );


      int filtered =
        (int)filteredPot[i];


      // ===============================================
      // 3. Servo 목표각 계산
      // ===============================================

      int targetAngle =
        potToServo(
          i,
          filtered
        );


      // ===============================================
      // 4. 끝점인지 확인
      // ===============================================

      bool atEndpoint =

        rawPot <=
        potMin[i] + ENDPOINT_SNAP

        ||

        rawPot >=
        potMax[i] - ENDPOINT_SNAP;


      // ===============================================
      // 5. Deadband
      //
      // 3도 미만 움직임은 완전히 무시
      // ===============================================

      if (
        atEndpoint
        ||
        abs(
          targetAngle -
          currentServoAngle[i]
        )
        >= SERVO_DEADBAND
      ) {

        if (
          targetAngle !=
          currentServoAngle[i]
        ) {

          currentServoAngle[i] =
            targetAngle;


          servos[i].write(
            currentServoAngle[i]
          );
        }
      }
    }
  }
}