// ======================================================
// 6축 마스터암 가변저항 캘리브레이션 코드
// Arduino UNO
//
// 1~6 : 관절 선택
// S   : 선택 관절 캘리브레이션 시작
// E   : 캘리브레이션 종료
// C   : 현재 위치를 CENTER로 저장
// M   : 실시간 모니터링 ON/OFF
// P   : 전체 캘리브레이션 결과 출력
// R   : 선택 관절 캘리브레이션 초기화
// ======================================================


const int JOINT_COUNT = 6;

const int potPins[JOINT_COUNT] = {
  A0, A1, A2, A3, A4, A5
};


// 측정값
int potValue[JOINT_COUNT];


// 캘리브레이션 값
int potMin[JOINT_COUNT] = {
  1023, 1023, 1023, 1023, 1023, 1023
};

int potMax[JOINT_COUNT] = {
  0, 0, 0, 0, 0, 0
};

int potCenter[JOINT_COUNT] = {
  -1, -1, -1, -1, -1, -1
};


// 선택된 관절
int selectedJoint = 0;


// 캘리브레이션 상태
bool calibrating = false;


// 실시간 모니터링
bool monitorMode = false;


// 출력 시간
unsigned long lastPrintTime = 0;


// ======================================================
// 노이즈 감소용 평균값 읽기
// ======================================================

int readPotAverage(int pin) {

  long sum = 0;

  const int SAMPLE_COUNT = 10;

  for (int i = 0; i < SAMPLE_COUNT; i++) {

    sum += analogRead(pin);

    delayMicroseconds(300);

  }

  return sum / SAMPLE_COUNT;
}


// ======================================================
// 모든 가변저항 읽기
// ======================================================

void readAllPots() {

  for (int i = 0; i < JOINT_COUNT; i++) {

    potValue[i] = readPotAverage(potPins[i]);

  }
}


// ======================================================
// 선택된 관절 캘리브레이션
// ======================================================

void updateCalibration() {

  if (!calibrating)
    return;


  int value = potValue[selectedJoint];


  if (value < potMin[selectedJoint]) {

    potMin[selectedJoint] = value;

  }


  if (value > potMax[selectedJoint]) {

    potMax[selectedJoint] = value;

  }
}


// ======================================================
// ADC → 0~180도 변환
// ======================================================

int getMappedAngle(int joint) {

  // 아직 정상적으로 캘리브레이션되지 않음
  if (potMax[joint] <= potMin[joint]) {

    return -1;

  }


  int value = potValue[joint];


  value = constrain(
    value,
    potMin[joint],
    potMax[joint]
  );


  int angle = map(
    value,
    potMin[joint],
    potMax[joint],
    0,
    180
  );


  return angle;
}


// ======================================================
// 현재 선택 관절 정보
// ======================================================

void printSelectedJoint() {

  int j = selectedJoint;


  Serial.print("J");
  Serial.print(j + 1);

  Serial.print(" | RAW = ");
  Serial.print(potValue[j]);


  Serial.print(" | MIN = ");

  if (potMin[j] == 1023)
    Serial.print("?");
  else
    Serial.print(potMin[j]);


  Serial.print(" | MAX = ");

  if (potMax[j] == 0)
    Serial.print("?");
  else
    Serial.print(potMax[j]);


  Serial.print(" | CENTER = ");

  if (potCenter[j] == -1)
    Serial.print("?");
  else
    Serial.print(potCenter[j]);


  int angle = getMappedAngle(j);


  Serial.print(" | ANGLE = ");

  if (angle == -1)
    Serial.print("?");
  else {
    Serial.print(angle);
    Serial.print(" deg");
  }


  Serial.println();
}


// ======================================================
// 전체 결과 출력
// ======================================================

void printAllCalibration() {

  Serial.println();
  Serial.println("============================================================");
  Serial.println("               POTENTIOMETER CALIBRATION");
  Serial.println("============================================================");


  for (int i = 0; i < JOINT_COUNT; i++) {

    Serial.print("J");
    Serial.print(i + 1);


    Serial.print(" | MIN = ");

    if (potMin[i] == 1023)
      Serial.print("?");
    else
      Serial.print(potMin[i]);


    Serial.print(" | MAX = ");

    if (potMax[i] == 0)
      Serial.print("?");
    else
      Serial.print(potMax[i]);


    Serial.print(" | CENTER = ");

    if (potCenter[i] == -1)
      Serial.print("?");
    else
      Serial.print(potCenter[i]);


    Serial.print(" | RANGE = ");

    if (
      potMin[i] != 1023 &&
      potMax[i] != 0
    ) {

      Serial.print(
        potMax[i] - potMin[i]
      );

    }

    else {

      Serial.print("?");

    }


    Serial.println();

  }


  Serial.println("============================================================");
}


// ======================================================
// 도움말
// ======================================================

void printHelp() {

  Serial.println();
  Serial.println("================================================");
  Serial.println("     6 AXIS MASTER ARM POT CALIBRATION");
  Serial.println("================================================");

  Serial.println();
  Serial.println("1 ~ 6 : J1 ~ J6 선택");

  Serial.println();
  Serial.println("S : 캘리브레이션 시작");
  Serial.println("E : 캘리브레이션 종료");

  Serial.println();
  Serial.println("C : 현재 위치를 CENTER로 저장");

  Serial.println();
  Serial.println("M : 실시간 RAW 값 모니터링 ON/OFF");

  Serial.println();
  Serial.println("P : 전체 캘리브레이션 결과 출력");

  Serial.println();
  Serial.println("R : 선택 관절 측정값 초기화");

  Serial.println();
  Serial.println("================================================");
}


// ======================================================
// SETUP
// ======================================================

void setup() {

  Serial.begin(115200);

  delay(500);


  readAllPots();


  printHelp();


  Serial.println();
  Serial.println("현재 선택 관절 : J1");

}


// ======================================================
// LOOP
// ======================================================

void loop() {

  // ------------------------------------------
  // 가변저항 읽기
  // ------------------------------------------

  readAllPots();


  // ------------------------------------------
  // 캘리브레이션 중이면 MIN / MAX 자동 갱신
  // ------------------------------------------

  updateCalibration();


  // ------------------------------------------
  // 모니터 모드
  // ------------------------------------------

  if (monitorMode) {

    if (millis() - lastPrintTime >= 100) {

      lastPrintTime = millis();

      printSelectedJoint();

    }

  }


  // ------------------------------------------
  // Serial 입력
  // ------------------------------------------

  if (Serial.available() <= 0)
    return;


  char command = Serial.read();


  // 소문자 → 대문자
  if (command >= 'a' && command <= 'z') {

    command -= 32;

  }


  // 엔터 무시
  if (command == '\n' || command == '\r') {

    return;

  }


  // ======================================================
  // J1 ~ J6 선택
  // ======================================================

  if (command >= '1' && command <= '6') {

    selectedJoint = command - '1';

    calibrating = false;


    Serial.println();

    Serial.print("===== J");
    Serial.print(selectedJoint + 1);
    Serial.println(" SELECTED =====");


    printSelectedJoint();

    return;
  }


  // ======================================================
  // Calibration Start
  // ======================================================

  if (command == 'S') {

    potMin[selectedJoint] = 1023;
    potMax[selectedJoint] = 0;


    calibrating = true;


    Serial.println();
    Serial.print("J");
    Serial.print(selectedJoint + 1);

    Serial.println(" CALIBRATION START");


    Serial.println(
      "관절을 MIN 끝 ↔ MAX 끝까지 여러 번 천천히 움직이세요."
    );

    Serial.println(
      "완료되면 E를 입력하세요."
    );

  }


  // ======================================================
  // Calibration End
  // ======================================================

  else if (command == 'E') {

    calibrating = false;


    Serial.println();
    Serial.print("J");
    Serial.print(selectedJoint + 1);

    Serial.println(" CALIBRATION END");


    Serial.print("MIN = ");
    Serial.println(
      potMin[selectedJoint]
    );


    Serial.print("MAX = ");
    Serial.println(
      potMax[selectedJoint]
    );


    Serial.print("ADC RANGE = ");
    Serial.println(
      potMax[selectedJoint] -
      potMin[selectedJoint]
    );

  }


  // ======================================================
  // CENTER 저장
  // ======================================================

  else if (command == 'C') {

    potCenter[selectedJoint] =
      potValue[selectedJoint];


    Serial.print("J");
    Serial.print(selectedJoint + 1);

    Serial.print(" CENTER = ");

    Serial.println(
      potCenter[selectedJoint]
    );

  }


  // ======================================================
  // Monitor
  // ======================================================

  else if (command == 'M') {

    monitorMode = !monitorMode;


    if (monitorMode) {

      Serial.println(
        "MONITOR ON"
      );

    }

    else {

      Serial.println(
        "MONITOR OFF"
      );

    }

  }


  // ======================================================
  // 전체 데이터
  // ======================================================

  else if (command == 'P') {

    printAllCalibration();

  }


  // ======================================================
  // Reset
  // ======================================================

  else if (command == 'R') {

    potMin[selectedJoint] = 1023;

    potMax[selectedJoint] = 0;

    potCenter[selectedJoint] = -1;


    calibrating = false;


    Serial.print("J");
    Serial.print(selectedJoint + 1);

    Serial.println(
      " CALIBRATION RESET"
    );

  }

}