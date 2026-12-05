#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#define TRIG_PIN 3
#define ECHO_PIN 1
#define PRESSURE_PIN 0
// Simulation only. Verify against Wokwi slider; never use on physical hardware.
#define SIMULATION_FACTOR 16.0
const char* DEVICE_ID="AGAL-DEV-001";
const char* DEVICE_KEY="REPLACE_WITH_PRIVATE_DEVICE_KEY";
const char* URL="https://agal-e09y.onrender.com/api/safety/readings";
void setup(){Serial.begin(115200);pinMode(TRIG_PIN,OUTPUT);pinMode(ECHO_PIN,INPUT);analogReadResolution(12);WiFi.begin("Wokwi-GUEST","",6);}
void loop(){
 digitalWrite(TRIG_PIN,LOW);delayMicroseconds(2);digitalWrite(TRIG_PIN,HIGH);delayMicroseconds(10);digitalWrite(TRIG_PIN,LOW);
 unsigned long duration=pulseIn(ECHO_PIN,HIGH,30000UL);
 float d=duration*SIMULATION_FACTOR/58.0;float p=analogRead(PRESSURE_PIN)*100.0/4095.0;
 String ds=(duration && d>=2 && d<=450)?String(d,2):String("null");
 Serial.printf("Distance: %s cm | pressure: %.2f%%\n",ds.c_str(),p);
 if(WiFi.status()==WL_CONNECTED){
  WiFiClientSecure client;client.setInsecure(); // private simulation only; production requires verified TLS
  HTTPClient http;http.setTimeout(8000);if(http.begin(client,URL)){
   http.addHeader("Content-Type","application/json");http.addHeader("X-Sensor-Key",DEVICE_KEY);
   String body=String("{\"device_id\":\"")+DEVICE_ID+"\",\"distance\":"+ds+",\"pressure\":"+String(p,2)+"}";
   int code=http.POST(body);Serial.printf("AGAL HTTP: %d\n",code);http.end();
  }
 }else{Serial.println("WiFi offline");WiFi.reconnect();}
 delay(3000);
}
