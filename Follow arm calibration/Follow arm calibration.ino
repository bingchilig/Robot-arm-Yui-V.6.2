#include <Servo.h>

const int SERVO_COUNT = 6;
const int servoPins[SERVO_COUNT] = {3, 5, 6, 9, 10, 11};

Servo servos[SERVO_COUNT];

int currentAngle[SERVO_COUNT] = {90, 90, 90, 90, 90, 90};

int minAngle[SERVO_COUNT] = {-1, -1, -1, -1, -1, -1};
int maxAngle[SERVO_COUNT] = {-1, -1, -1, -1, -1, -1};

int selectedServo = 0;

bool emergencyStop = false;


// =============================
// 모든 서보 연결
// =============================
void attachAllServos() {

  for (int i = 0; i < SERVO_COUNT; i++) {

    servos[i].attach(servoPins[i]);
    servos[i].write(currentAngle[i]);

  }
}


// =============================
// 부드럽고 빠르게 이동
// =============================
void moveSelectedServo(int amount) {

  if (emergencyStop)
    return;

  int startAngle = currentAngle[selectedServo];

  int targetAngle = startAngle + amount;

  targetAngle = constrain(targetAngle, 0, 180);


  // + 방향
  if (targetAngle > startAngle) {

    for (int angle = startAngle; angle <= targetAngle; angle++) {

      servos[selectedServo].write(angle);

      currentAngle[selectedServo] = angle;

      delay(8);
    }

  }


  // - 방향
  else if (targetAngle < startAngle) {

    for (int angle = startAngle; angle >= targetAngle; angle--) {

      servos[selectedServo].write(angle);

      currentAngle[selectedServo] = angle;

      delay(8);
    }

  }


  Serial.print("J");
  Serial.print(selectedServo + 1);

  Serial.print(" = ");

  Serial.print(currentAngle[selectedServo]);

  Serial.println(" deg");
}


// =============================
// Emergency Stop
// =============================
void emergencyStopAll() {

  for (int i = 0; i < SERVO_COUNT; i++) {
    servos[i].detach();
  }

  emergencyStop = true;

  Serial.println();
  Serial.println("!!!!!!!!!!!!!!!!!!!!!!!!");
  Serial.println("   EMERGENCY STOP");
  Serial.println("ENTER : RESUME");
  Serial.println("!!!!!!!!!!!!!!!!!!!!!!!!");
}


// =============================
// 다시 시작
// =============================
void resumeServos() {

  attachAllServos();

  emergencyStop = false;

  Serial.println();
  Serial.println("SERVO CONTROL RESUMED");
}


// =============================
// 상태 출력
// =============================
void printStatus() {

  Serial.println();
  Serial.println("==============================================");
  Serial.println("               SERVO RANGE DATA");
  Serial.println("==============================================");

  for (int i = 0; i < SERVO_COUNT; i++) {

    Serial.print("J");
    Serial.print(i + 1);

    Serial.print(" | NOW: ");
    Serial.print(currentAngle[i]);

    Serial.print(" | MIN: ");

    if (minAngle[i] == -1)
      Serial.print("?");
    else
      Serial.print(minAngle[i]);

    Serial.print(" | MAX: ");

    if (maxAngle[i] == -1)
      Serial.print("?");
    else
      Serial.print(maxAngle[i]);

    Serial.print(" | CENTER: ");

    if (minAngle[i] != -1 && maxAngle[i] != -1) {

      int center = (minAngle[i] + maxAngle[i]) / 2;

      Serial.print(center);

    } else {

      Serial.print("?");

    }

    Serial.println();
  }

  Serial.println("==============================================");
}


// =============================
// 도움말
// =============================
void printHelp() {

  Serial.println();
  Serial.println("====================================");
  Serial.println("       6 AXIS SERVO RANGE TEST");
  Serial.println("====================================");

  Serial.println("1 ~ 6 : 관절 선택");

  Serial.println();
  Serial.println("--- FAST ---");
  Serial.println("A : -15 deg");
  Serial.println("D : +15 deg");

  Serial.println();
  Serial.println("--- MEDIUM ---");
  Serial.println("Q : -5 deg");
  Serial.println("E : +5 deg");

  Serial.println();
  Serial.println("--- FINE ---");
  Serial.println("Z : -1 deg");
  Serial.println("C : +1 deg");

  Serial.println();
  Serial.println("--- RANGE SAVE ---");
  Serial.println("N : 현재 위치를 MIN으로 저장");
  Serial.println("M : 현재 위치를 MAX로 저장");

  Serial.println();
  Serial.println("X : 중앙값으로 이동");
  Serial.println("P : 전체 값 출력");

  Serial.println();
  Serial.println("SPACE : EMERGENCY STOP");
  Serial.println("ENTER : RESUME");

  Serial.println("====================================");
}


// =============================
// SETUP
// =============================
void setup() {

  Serial.begin(115200);

  attachAllServos();

  delay(500);

  printHelp();

  Serial.println();
  Serial.println("현재 선택 관절 : J1");
}


// =============================
// LOOP
// =============================
void loop() {

  if (Serial.available() == 0)
    return;


  char command = Serial.read();


  // 소문자로 들어와도 대문자로 변환
  if (command >= 'a' && command <= 'z') {

    command = command - 32;

  }


  // =============================
  // SPACE = EMERGENCY STOP
  // =============================
  if (command == ' ') {

    emergencyStopAll();

    return;
  }


  // =============================
  // ENTER = RESUME
  // =============================
  if (command == '\n' || command == '\r') {

    if (emergencyStop) {

      resumeServos();

    }

    return;
  }


  if (emergencyStop)
    return;


  // =============================
  // 관절 선택
  // =============================
  if (command >= '1' && command <= '6') {

    selectedServo = command - '1';

    Serial.println();
    Serial.print("===== J");
    Serial.print(selectedServo + 1);
    Serial.println(" SELECTED =====");

    Serial.print("현재 각도 : ");
    Serial.println(currentAngle[selectedServo]);

    return;
  }


  // =============================
  // 빠른 이동
  // =============================
  if (command == 'A') {

    moveSelectedServo(-15);

  }

  else if (command == 'D') {

    moveSelectedServo(+15);

  }


  // =============================
  // 중간 이동
  // =============================
  else if (command == 'Q') {

    moveSelectedServo(-5);

  }

  else if (command == 'E') {

    moveSelectedServo(+5);

  }


  // =============================
  // 미세 이동
  // =============================
  else if (command == 'Z') {

    moveSelectedServo(-1);

  }

  else if (command == 'C') {

    moveSelectedServo(+1);

  }


  // =============================
  // MIN 저장
  // =============================
  else if (command == 'N') {

    minAngle[selectedServo] = currentAngle[selectedServo];

    Serial.print("J");
    Serial.print(selectedServo + 1);

    Serial.print(" MIN = ");

    Serial.println(minAngle[selectedServo]);

  }


  // =============================
  // MAX 저장
  // =============================
  else if (command == 'M') {

    maxAngle[selectedServo] = currentAngle[selectedServo];

    Serial.print("J");
    Serial.print(selectedServo + 1);

    Serial.print(" MAX = ");

    Serial.println(maxAngle[selectedServo]);

  }


  // =============================
  // CENTER로 이동
  // =============================
  else if (command == 'X') {

    if (
      minAngle[selectedServo] == -1 ||
      maxAngle[selectedServo] == -1
    ) {

      Serial.println("먼저 MIN(N), MAX(M)을 저장하세요.");

      return;
    }


    int center =
      (minAngle[selectedServo] + maxAngle[selectedServo]) / 2;


    int amount =
      center - currentAngle[selectedServo];
 

    moveSelectedServo(amount);


    Serial.print("CENTER = ");
    Serial.println(center);

  }


  // =============================
  // 전체 값 출력
  // =============================
  else if (command == 'P') {

    printStatus();

  }
}