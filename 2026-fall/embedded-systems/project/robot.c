      /*
 * ==========================================================================
 *  ENGELDEN KACAN OTONOM ROBOT  -  BM415 Gomulu Sistemler Donem Projesi
 *  Kart     : STM32F4 Discovery (STM32F407VG)
 *  Derleyici: mikroC PRO for ARM
 *  Yazar    : Zehra MENEKSE
 *  Durum    : Surum 1.2 - mikroC PRO for ARM'de derlendi, STM32F4 kartinda denendi ve calisti
 * ==========================================================================
 *
 *  Kemik yapi (her dongude):  ALGILA  ->  KARAR VER  ->  HAREKET ET
 *
 *    Goz        : HC-SR04 ultrasonik sensor  (TIM2 input capture ile sure olcumu)
 *    Boyun      : SG92R servo                (TIM3 PWM, 50 Hz, aci kontrolu)
 *    Tekerlekler: L298N + 2 DC motor         (TIM1 PWM ile hiz, GPIO ile yon)
 *    Beyin      : STM32F407                  (durum makinesi)
 *    Konusma    : USART2 + CP2102 USB-TTL     (PC'ye CSV kayit: mesafe, aci, durum)
 *    Destek     : PA0 butonu (EXTI0) ile baslat/durdur, PD12-15 durum LED'leri
 *
 *  Pin plani (UM1472 Tablo 7'ye gore hepsi "free I/O"; PA0 = kullanici butonu,
 *  PD12-15 = kart LED'leri):
 *    PB0  -> HC-SR04 TRIG          (GPIO cikis)
 *    PA15 -> HC-SR04 ECHO          (TIM2_CH1, AF1, input capture; FT = 5V toleransli)
 *    PE9  -> L298N ENA (sol hiz)   (TIM1_CH1 PWM)
 *    PE11 -> L298N ENB (sag hiz)   (TIM1_CH2 PWM)
 *    PE7  -> L298N IN1  PE8 -> IN2 (sol motor yonu)
 *    PE10 -> L298N IN3  PE12-> IN4 (sag motor yonu)
 *    PC6  -> Servo sinyal (turuncu kablo)  (TIM3_CH1 PWM, 50 Hz)
 *    PA2  -> USART2 TX  -> CP2102 (HW-598) RXD
 *    PA3  -> USART2 RX  <- CP2102 (HW-598) TXD
 *    GND  -> CP2102 GND (ortak toprak). CP2102'nin 5V/3V3 pinini KARTA BAGLAMA:
 *            kart kendi USB'sinden, CP2102 PC'nin USB'sinden beslenir.
 *    PA0  -> Kullanici butonu (kart uzerinde, EXTI0)
 *    PD12 yesil, PD13 turuncu, PD14 kirmizi, PD15 mavi LED (kart uzerinde)
 *
 *  ONEMLI VARSAYIM: mikroC projesinin saat ayari 168 MHz (derste kullanilan
 *  ayar). Boylece APB1 zamanlayici saati 84 MHz olur (TIM2, TIM3), APB2
 *  zamanlayici saati 168 MHz olur (TIM1). Farkli ise TIM2_PSC degerini degistir.
 *
 *  "DOGRULANMADI" yazan her yer kartta/derleyicide denenmedi.
 * ==========================================================================
 */

/* ------------------------------------------------------------------------
 *  0) CALISMA MODU
 *  Robotu parca parca ayaga kaldirmak icin once test modlarini kullan.
 *  Sadece BIR satirin basindaki // isaretini kaldir.
 * ------------------------------------------------------------------------ */
#define MOD_ROBOT              /* tam otonom robot                          */
//#define MOD_TEST_MOTOR       /* 1. test: tekerlekler ileri/geri/don/dur     */
//#define MOD_TEST_MESAFE      /* 2. test: mesafeyi UART'a ve LED'lere yaz    */
//#define MOD_TEST_SERVO       /* 3. test: servoyu 30-90-150 derece gezdir    */

/* ------------------------------------------------------------------------
 *  1) DERSTE OLMAYAN YAZMACLAR (RM0090 adresleriyle)
 *  Neden adresle yazdik? mikroC'de bu yazmaclarin adlari surumden surume
 *  degisebiliyor (ornegin CCMR1 icin TIM2_CCMR1_Input / _Output gibi).
 *  Adresle yazinca derleyicinin hangi adi kullandigi onemli olmaz.
 *  Adresler: RM0090, Bolum 2.3 (bellek haritasi) ve TIM2-5 / GPIO / RCC
 *  yazmac tablolari.  DOGRULANMADI: kartta denenmedi.
 * ------------------------------------------------------------------------ */
#define REG32(adres)   (*(volatile unsigned long *)(adres))

#define R_RCC_AHB1ENR  REG32(0x40023830)  /* GPIO portlarinin saati       */
#define R_RCC_APB1ENR  REG32(0x40023840)  /* TIM2 (bit0), TIM3 (bit1)...   */

#define R_GPIOA_MODER  REG32(0x40020000)  /* pin modu: 00 giris, 01 cikis, 10 alternatif */
#define R_GPIOA_PUPDR  REG32(0x4002000C)  /* pull-up / pull-down           */
#define R_GPIOA_IDR    REG32(0x40020010)  /* giris verisi                  */
#define R_GPIOA_AFRH   REG32(0x40020024)  /* pin 8-15 alternatif fonksiyon */

#define R_TIM2_CR1     REG32(0x40000000)  /* bit0 CEN: saymaya basla       */
#define R_TIM2_DIER    REG32(0x4000000C)  /* bit1 CC1IE: yakalama kesmesi  */
#define R_TIM2_SR      REG32(0x40000010)  /* bit1 CC1IF: yakalandi bayragi */
#define R_TIM2_EGR     REG32(0x40000014)  /* bit0 UG: PSC'yi hemen yukle   */
#define R_TIM2_CCMR1   REG32(0x40000018)  /* CC1S: kanal 1'i giris yap     */
#define R_TIM2_CCER    REG32(0x40000020)  /* CC1E, CC1P, CC1NP: kenar sec  */
#define R_TIM2_CNT     REG32(0x40000024)  /* sayac                         */
#define R_TIM2_PSC     REG32(0x40000028)  /* on bolucu                     */
#define R_TIM2_ARR     REG32(0x4000002C)  /* ust sinir (TIM2 32 bit)       */
#define R_TIM2_CCR1    REG32(0x40000034)  /* yakalanan sayac degeri        */

/* ------------------------------------------------------------------------
 *  2) AYARLAR (robot gelince olcup degistirecegin sayilar)
 * ------------------------------------------------------------------------ */
#define ENGEL_CM          25      /* bundan yakinsa "engel var" say            */
#define COK_YAKIN_CM      10      /* bundan yakinsa once biraz geri git         */
#define MAKS_MESAFE_CM   400      /* HC-SR04'un olcebildigi en uzak mesafe      */
#define ECHO_ZAMANASIMI_US 40000  /* 40 ms icinde yanki gelmezse "engel yok"    */

#define SEYIR_HIZI        70      /* duz giderken motor gucu, % (0-100)        */
#define DONUS_HIZI        70      /* yerinde donerken motor gucu, %            */
#define DONUS_MS         350      /* ~90 derece donmek icin sure (OLC, AYARLA) */
#define GERI_MS          300      /* cok yakinsa geri gitme suresi             */

#define SERVO_ORTA        90      /* sensor tam onu goruyor                    */
#define SERVO_SOL        150      /* sensor sola bakiyor                       */
#define SERVO_SAG         30      /* sensor saga bakiyor                       */
#define SERVO_MIN_US    1000      /* 0 derece darbe genisligi (mikrosaniye)    */
#define SERVO_MAKS_US   2000      /* 180 derece darbe genisligi                */
#define SERVO_BEKLE_MS   300      /* servo yerine otursun diye bekleme         */

/* ------------------------------------------------------------------------
 *  3) DURUMLAR (durum makinesi)
 * ------------------------------------------------------------------------ */
#define D_BEKLE   0   /* butona basilmasini bekliyor (mavi LED)            */
#define D_ILERI   1   /* yol acik, ileri gidiyor (yesil LED)               */
#define D_TARA    2   /* engel var, durdu, saga sola bakiyor (turuncu LED) */
#define D_DON     3   /* en acik tarafa donuyor (turuncu LED)              */
#define D_GERI    4   /* cok yakin, geri kaciyor (kirmizi LED)             */

/* ------------------------------------------------------------------------
 *  4) GLOBAL DEGISKENLER
 *  volatile: kesme icinde degisen degiskenler; derleyici bunlari
 *  "hic degismiyor" sanip optimize etmesin diye.
 * ------------------------------------------------------------------------ */
volatile unsigned long echoBaslangic = 0;  /* yukselen kenardaki sayac degeri */
volatile unsigned long echoSure_us   = 0;  /* yankinin suresi (mikrosaniye)   */
volatile char          echoHazir     = 0;  /* 1 = yeni olcum geldi            */
volatile char          butonBasildi  = 0;  /* EXTI0 kesmesi bunu 1 yapar      */

unsigned int  motorPeriyot = 0;   /* PWM_TIM1_Init'in dondurdugu deger (%100) */
unsigned int  servoPeriyot = 0;   /* PWM_TIM3_Init'in dondurdugu deger (20 ms)*/
char          calisiyor    = 0;   /* buton ile acilip kapanir                 */
char          durum        = D_BEKLE;
unsigned long mesafe       = 0;   /* son olculen on mesafe (cm)               */
char          metin[12];          /* UART'a yazmak icin sayi->metin tamponu   */
unsigned long sonSure_us   = 0;   /* son olcumun ham yanki suresi (us), 0=yok */
unsigned int  servoSimdiki = 90;  /* servonun son gonderilen acisi (derece)   */
unsigned long kayitNo      = 0;   /* UART kayit satiri sira numarasi          */

/* ==========================================================================
 *  KESMELER
 * ========================================================================== */

/* TIM2 kanal 1 yakalama kesmesi: ECHO pininde her kenarda calisir.
 * Yukselen kenar: darbe basladi -> sayaci kaydet.
 * Dusen kenar   : darbe bitti   -> fark = darbenin suresi (1 tik = 1 us).   */
void Echo_Kesmesi() iv IVT_INT_TIM2 ics ICS_AUTO {
    unsigned long yakalanan;
    yakalanan = R_TIM2_CCR1;          /* CCR1'i okumak CC1IF bayragini da temizler */
    R_TIM2_SR = 0;                    /* yine de bayraklari temizle (derste ogrendigimiz kural) */

    if (R_GPIOA_IDR & (1UL << 15)) {  /* pin su an 1 ise bu yukselen kenardi */
        echoBaslangic = yakalanan;
    } else {                          /* pin 0 ise dusen kenardi */
        echoSure_us = yakalanan - echoBaslangic;  /* 32 bit tasmada da dogru cikar */
        echoHazir = 1;
    }
}

/* PA0 butonu: sadece bayrak kaldirir. Sicrama (bounce) temizligi main'de. */
void Buton_Kesmesi() iv IVT_INT_EXTI0 ics ICS_AUTO {
    EXTI_PR = 1;                      /* bekleme bayragini 1 yazarak temizle */
    butonBasildi = 1;
}

/* ==========================================================================
 *  MODUL 1: LED'LER (durum gostergesi)
 * ========================================================================== */
void LedYak(char durumKodu) {
    GPIOD_ODR &= ~0xF000UL;                       /* PD12-15 hepsini sondur */
    if (durumKodu == D_BEKLE) GPIOD_ODR |= (1UL << 15);   /* mavi    */
    if (durumKodu == D_ILERI) GPIOD_ODR |= (1UL << 12);   /* yesil   */
    if (durumKodu == D_TARA)  GPIOD_ODR |= (1UL << 13);   /* turuncu */
    if (durumKodu == D_DON)   GPIOD_ODR |= (1UL << 13);   /* turuncu */
    if (durumKodu == D_GERI)  GPIOD_ODR |= (1UL << 14);   /* kirmizi */
}

/* ==========================================================================
 *  MODUL 2: UART (PC'ye metin yazma)  - USART2, PA2/PA3, 9600 baud
 * ========================================================================== */
void UartKurulum() {
    UART2_Init_Advanced(9600, _UART_8_BIT_DATA, _UART_NOPARITY,
                        _UART_ONE_STOPBIT, &_GPIO_MODULE_USART2_PA23);
    Delay_ms(100);
}

void UartSayiYaz(unsigned long sayi) {
    LongWordToStr(sayi, metin);       /* DOGRULANMADI: mikroC Conversions kutuphanesi */
    UART2_Write_Text(metin);
}

void UartDurumYaz(char durumKodu) {
    if (durumKodu == D_BEKLE) UART2_Write_Text("BEKLE");
    if (durumKodu == D_ILERI) UART2_Write_Text("ILERI");
    if (durumKodu == D_TARA)  UART2_Write_Text("TARA");
    if (durumKodu == D_DON)   UART2_Write_Text("DON");
    if (durumKodu == D_GERI)  UART2_Write_Text("GERI");
}

/* --------------------------------------------------------------------------
 *  KAYIT (LOG) SATIRLARI  -  CP2102 USB-TTL ile PC'deki seri terminale gider
 *  Her satir virgulle ayrilir; terminal kaydi .csv olarak kaydedilip
 *  Excel/LibreOffice ile acilabilir. '#' ile baslayan satirlar aciklamadir.
 *    M,no,sure_us,cm              -> MOD_TEST_MESAFE (Tablo 5.1 icin)
 *    R,no,durum,aci,on_cm         -> MOD_ROBOT ana dongu, her olcumde
 *    T,no,sol_cm,sag_cm,karar     -> MOD_ROBOT tarama sonucu (Tablo 5.2 icin)
 *  9600 baud'da 20 karakterlik bir satir ~21 ms surer; bu, olcumler
 *  arasindaki 60 ms beklemenin yaninda kabul edilebilir.
 * -------------------------------------------------------------------------- */
void UartVirgul()   { UART2_Write(','); }     /* DOGRULANMADI: UART2_Write(char) */
void UartSatirSonu(){ UART2_Write_Text("\r\n"); }

void KayitBaslikYaz() {
    UART2_Write_Text("# Engelden kacan robot - USART2 9600 8N1\r\n");
    UART2_Write_Text("# M,no,sure_us,cm | R,no,durum,aci,on_cm | T,no,sol_cm,sag_cm,karar\r\n");
}

void KayitMesafe(unsigned long cm) {
    kayitNo++;
    UART2_Write_Text("M");  UartVirgul();
    UartSayiYaz(kayitNo);   UartVirgul();
    UartSayiYaz(sonSure_us);UartVirgul();
    UartSayiYaz(cm);        UartSatirSonu();
}

void KayitRobot() {
    kayitNo++;
    UART2_Write_Text("R");  UartVirgul();
    UartSayiYaz(kayitNo);   UartVirgul();
    UartDurumYaz(durum);    UartVirgul();
    UartSayiYaz(servoSimdiki); UartVirgul();
    UartSayiYaz(mesafe);    UartSatirSonu();
}

/* karar: 'L' sola, 'R' saga, 'G' iki taraf kapali -> geri don (~180 derece) */
void KayitTarama(unsigned long sol, unsigned long sag, char karar) {
    kayitNo++;
    UART2_Write_Text("T");  UartVirgul();
    UartSayiYaz(kayitNo);   UartVirgul();
    UartSayiYaz(sol);       UartVirgul();
    UartSayiYaz(sag);       UartVirgul();
    if (karar == 'L') UART2_Write_Text("SOL");
    if (karar == 'R') UART2_Write_Text("SAG");
    if (karar == 'G') UART2_Write_Text("GERI_DON");
    UartSatirSonu();
}

/* ==========================================================================
 *  MODUL 3: GOZ - HC-SR04 ile mesafe olcumu (TIM2 input capture)
 *
 *  Nasil calisir?
 *   1) TRIG pinine 10 us'lik bir darbe gonderilir.
 *   2) Sensor 8 tane 40 kHz ses dalgasi yollar ve ECHO pinini 1 yapar.
 *   3) Yanki donunce ECHO pinini 0 yapar.
 *   4) ECHO'nun 1 kaldigi sure = sesin gidip gelme suresi.
 *   5) Mesafe (cm) = sure (us) / 58   (ses 343 m/s, gidis+donus)
 *
 *  Timer neden? Delay ile saymak CPU'yu kilitler ve hassas degildir.
 *  Input capture'da donanim, kenar geldigi ANDA sayaci CCR1'e kopyalar.
 * ========================================================================== */
void MesafeKurulum() {
    /* TRIG: PB0 normal cikis */
    GPIO_Digital_Output(&GPIOB_BASE, _GPIO_PINMASK_0);
    GPIOB_ODR &= ~(1UL << 0);

    /* ECHO: PA15'i TIM2_CH1 (AF1) yap. PA15 resetten sonra JTDI'dir;
     * MODER'i "alternatif" yapinca bu gorev birakilir (SWD programlama PA13/PA14
     * kullandigi icin karta kod yuklemeyi etkilemez). */
    R_RCC_AHB1ENR |= (1UL << 0);                         /* GPIOA saati      */
    R_GPIOA_MODER  = (R_GPIOA_MODER & ~(3UL << 30)) | (2UL << 30);  /* 10 = AF   */
    R_GPIOA_AFRH   = (R_GPIOA_AFRH  & ~(0xFUL << 28)) | (1UL << 28); /* AF1=TIM2 */
    R_GPIOA_PUPDR  = (R_GPIOA_PUPDR & ~(3UL << 30)) | (2UL << 30);  /* pull-down (JTDI'nin pull-up'i yerine) */

    /* TIM2: 1 MHz say (1 tik = 1 us), 32 bit, sonsuza kadar */
    R_RCC_APB1ENR |= (1UL << 0);      /* 1. TIM2 saati (bit0)                 */
    R_TIM2_PSC = 83;                  /* 2. 84 MHz / (83+1) = 1 MHz            */
    R_TIM2_ARR = 0xFFFFFFFF;          /* 3. 32 bit sonuna kadar say            */
    R_TIM2_EGR = 1;                   /*    UG: PSC hemen gecerli olsun        */
    R_TIM2_SR  = 0;

    /* Kanal 1 = giris, TI1'e bagli (CC1S = 01), kucuk bir gurultu filtresi (IC1F = 0011) */
    R_TIM2_CCMR1 = (R_TIM2_CCMR1 & ~0xFFUL) | (1UL << 0) | (3UL << 4);
    /* Iki kenarda da yakala: CC1P = 1 ve CC1NP = 1, sonra kanali ac: CC1E = 1 */
    R_TIM2_CCER  = (R_TIM2_CCER & ~0xFUL) | (1UL << 1) | (1UL << 3) | (1UL << 0);

    R_TIM2_DIER |= (1UL << 1);        /* 4. CC1IE: yakalama kesmesi (timer tarafi) */
    NVIC_IntEnable(IVT_INT_TIM2);     /* 5. NVIC izni (CPU tarafi)             */
    R_TIM2_CR1  |= (1UL << 0);        /* 6. CEN: basla                         */
}

/* Bir olcum yapar, sonucu cm olarak dondurur.
 * Yanki gelmezse (onu cok bos ya da sensor bagli degil) MAKS_MESAFE_CM doner.
 * Not: Delay_us dongusu yuzunden bekleme suresi yazilandan biraz uzun olur; sorun degil. */
unsigned long MesafeOlc() {
    unsigned long bekleme = 0;
    unsigned long cm;

    echoHazir = 0;

    /* 10 us TRIG darbesi */
    GPIOB_ODR |=  (1UL << 0);
    Delay_us(10);
    GPIOB_ODR &= ~(1UL << 0);

    /* Kesme olcumu bitirene kadar bekle (en fazla 40 ms; sensor engel
     * bulamazsa ECHO'yu ~38 ms acik tutar) */
    while (!echoHazir && bekleme < ECHO_ZAMANASIMI_US) {
        Delay_us(10);
        bekleme += 10;
    }

    if (echoHazir) {
        sonSure_us = echoSure_us;
        cm = echoSure_us / 58;
        if (cm > MAKS_MESAFE_CM) cm = MAKS_MESAFE_CM;
    } else {
        sonSure_us = 0;
        cm = MAKS_MESAFE_CM;          /* yanki yok: onu bos say */
    }

    Delay_ms(60);   /* HC-SR04 iki olcum arasi en az ~60 ms ister (eski yanki karismasin) */
    return cm;
}

/* ==========================================================================
 *  MODUL 4: BOYUN - SG92R servo (TIM3_CH1, PC6, 50 Hz)
 *
 *  Derste PWM'i LED parlakligi icin kullandik (10 kHz, % doluluk).
 *  Servoda frekans 50 Hz (periyot 20 ms) ve onemli olan darbenin SURESI:
 *      1,0 ms -> 0 derece     1,5 ms -> 90 derece     2,0 ms -> 180 derece
 *  duty = periyot * darbe_us / 20000
 * ========================================================================== */

    void ServoKurulum() {
    GPIO_Digital_Output(&GPIOC_BASE, _GPIO_PINMASK_6);
    GPIOC_ODR &= ~(1UL << 6);
}

/* PWM kutuphanesi yerine darbeyi elle uretiyoruz (kartta test edildi).
 * 30 derece = 1167 us, 90 = 1500 us, 150 = 1833 us, periyot ~20 ms.
 * 15 darbe = ~300 ms, servo yerine oturur. */
void ServoAci(unsigned int aci) {
    unsigned int i;
    servoSimdiki = aci;
    for (i = 0; i < 15; i++) {
        GPIOC_ODR |= (1UL << 6);
        if (aci <= 60)       Delay_us(1167);
        else if (aci <= 120) Delay_us(1500);
        else                 Delay_us(1833);
        GPIOC_ODR &= ~(1UL << 6);
        Delay_ms(18);
    }
}
/* ==========================================================================
 *  MODUL 5: TEKERLEKLER - L298N ile iki DC motor
 *
 *  L298N bir H-koprusu: IN1/IN2 sol motorun YONUNU, ENA HIZINI belirler.
 *      IN1=1, IN2=0 -> ileri     IN1=0, IN2=1 -> geri     IN1=IN2 -> dur (fren)
 *  ENA'ya PWM verince ortalama gerilim, yani hiz ayarlanir (derste LED
 *  parlakligini ayarladigimiz mantigin aynisi, burada motor icin).
 *  Ilk denemede ENA/ENB jumper'lari takili ise motorlar hep tam hizda doner;
 *  PWM hiz kontrolu icin jumper'lari cikarip PE9/PE11'i bagla.
 * ========================================================================== */
void MotorKurulum() {
    GPIO_Digital_Output(&GPIOE_BASE, _GPIO_PINMASK_7 | _GPIO_PINMASK_8 |
                                     _GPIO_PINMASK_10 | _GPIO_PINMASK_12);
    GPIOE_ODR &= ~((1UL << 7) | (1UL << 8) | (1UL << 10) | (1UL << 12));

    motorPeriyot = PWM_TIM1_Init(1000);   /* 1 kHz: L298N icin uygun bir PWM frekansi */
    PWM_TIM1_Set_Duty(0, _PWM_NON_INVERTED, _PWM_CHANNEL1);
    PWM_TIM1_Set_Duty(0, _PWM_NON_INVERTED, _PWM_CHANNEL2);
    PWM_TIM1_Start(_PWM_CHANNEL1, &_GPIO_MODULE_TIM1_CH1_PE9);
    PWM_TIM1_Start(_PWM_CHANNEL2, &_GPIO_MODULE_TIM1_CH2_PE11);
}

void MotorHiz(unsigned int solYuzde, unsigned int sagYuzde) {
    PWM_TIM1_Set_Duty((unsigned int)(((unsigned long)motorPeriyot * solYuzde) / 100),
                      _PWM_NON_INVERTED, _PWM_CHANNEL1);
    PWM_TIM1_Set_Duty((unsigned int)(((unsigned long)motorPeriyot * sagYuzde) / 100),
                      _PWM_NON_INVERTED, _PWM_CHANNEL2);
}

/* yon: 1 = ileri, -1 = geri, 0 = dur */
void SolMotor(int yon) {
    GPIOE_ODR &= ~((1UL << 7) | (1UL << 8));
    if (yon > 0) GPIOE_ODR |= (1UL << 7);   /* IN1 = 1 */
    if (yon < 0) GPIOE_ODR |= (1UL << 8);   /* IN2 = 1 */
}

void SagMotor(int yon) {
    GPIOE_ODR &= ~((1UL << 10) | (1UL << 12));
    if (yon > 0) GPIOE_ODR |= (1UL << 10);  /* IN3 = 1 */
    if (yon < 0) GPIOE_ODR |= (1UL << 12);  /* IN4 = 1 */
}

void Ileri()   { SolMotor( 1); SagMotor( 1); MotorHiz(SEYIR_HIZI, SEYIR_HIZI); }
void Geri()    { SolMotor(-1); SagMotor(-1); MotorHiz(SEYIR_HIZI, SEYIR_HIZI); }
void Dur()     { MotorHiz(0, 0); SolMotor(0); SagMotor(0); }
void SolaDon() { SolMotor(-1); SagMotor( 1); MotorHiz(DONUS_HIZI, DONUS_HIZI); }
void SagaDon() { SolMotor( 1); SagMotor(-1); MotorHiz(DONUS_HIZI, DONUS_HIZI); }

/* ==========================================================================
 *  MODUL 6: BUTON (PA0, EXTI0) - derste ogrendigimiz kurulumun aynisi
 * ========================================================================== */
void ButonKurulum() {
    GPIO_Digital_Input(&GPIOA_BASE, _GPIO_PINMASK_0);
    RCC_APB2ENR |= (1UL << 14);       /* SYSCFG saati (derste "muhendis notu") */
    SYSCFG_EXTICR1 &= ~0xFUL;         /* EXTI0 -> port A (kod 0000)  */
    EXTI_PR   = 1;                    /* eski bayragi temizle         */
    EXTI_FTSR &= ~1UL;                /* dusen kenar kapali           */
    EXTI_RTSR |= 1UL;                 /* yukselen kenar acik (basinca)*/
    EXTI_IMR  |= 1UL;                 /* EXTI0 maskesi acik           */
    NVIC_IntEnable(IVT_INT_EXTI0);
}

/* Sicrama temizligi: 50 ms sonra hala basili mi? Basiliysa birakilmasini bekle. */
char ButonGercektenBasildi() {
    if (!butonBasildi) return 0;
    Delay_ms(50);
    if (GPIOA_IDR & 1UL) {
        while (GPIOA_IDR & 1UL) { }   /* birakilana kadar bekle */
        Delay_ms(50);
        butonBasildi = 0;
        return 1;
    }
    butonBasildi = 0;                 /* sicramaydi, yok say */
    return 0;
}

/* ==========================================================================
 *  KURULUM
 * ========================================================================== */
void Kurulum() {
    GPIO_Digital_Output(&GPIOD_BASE, _GPIO_PINMASK_12 | _GPIO_PINMASK_13 |
                                     _GPIO_PINMASK_14 | _GPIO_PINMASK_15);
    UartKurulum();
    MotorKurulum();
    Dur();
    ServoKurulum();
    ServoAci(SERVO_ORTA);
    MesafeKurulum();
    ButonKurulum();
    LedYak(D_BEKLE);
    KayitBaslikYaz();
    UART2_Write_Text("# Robot hazir. Baslatmak icin mavi butona bas.\r\n");
}

/* ==========================================================================
 *  KARAR: sola ve saga bakip daha bos olan tarafa don
 * ========================================================================== */
void TaraVeDon() {
    unsigned long solMesafe, sagMesafe;

    durum = D_TARA;  LedYak(durum);
    ServoAci(SERVO_SOL);  solMesafe = MesafeOlc();
    ServoAci(SERVO_SAG);  sagMesafe = MesafeOlc();
    ServoAci(SERVO_ORTA);

    durum = D_DON;  LedYak(durum);
    if (solMesafe < ENGEL_CM && sagMesafe < ENGEL_CM) {
        KayitTarama(solMesafe, sagMesafe, 'G');
        SagaDon();  Delay_ms(2 * DONUS_MS);   /* iki taraf da kapali: geri don (~180 derece) */
    } else if (solMesafe > sagMesafe) {
        KayitTarama(solMesafe, sagMesafe, 'L');
        SolaDon();  Delay_ms(DONUS_MS);
    } else {
        KayitTarama(solMesafe, sagMesafe, 'R');
        SagaDon();  Delay_ms(DONUS_MS);
    }
    Dur();
}

/* ==========================================================================
 *  ANA PROGRAM
 * ========================================================================== */
void main() {
    Kurulum();

#ifdef MOD_TEST_MOTOR
    /* 1. TEST: robot havada (tekerlekler yere degmesin!). Sirayla:
     *  ileri 1 sn, dur, geri 1 sn, dur, sola don, dur, saga don, dur.
     *  Bir teker ters donuyorsa o motorun iki kablosunu L298N'de yer degistir. */
    while (1) {
        LedYak(D_ILERI); Ileri();   Delay_ms(1000); Dur(); Delay_ms(500);
        LedYak(D_GERI);  Geri();    Delay_ms(1000); Dur(); Delay_ms(500);
        LedYak(D_DON);   SolaDon(); Delay_ms(1000); Dur(); Delay_ms(500);
        LedYak(D_DON);   SagaDon(); Delay_ms(1000); Dur(); Delay_ms(2000);
    }
#endif

#ifdef MOD_TEST_MESAFE
    /* 2. TEST: elini sensorun onunde yaklastir/uzaklastir.
     *  > 50 cm yesil, 25-50 cm turuncu, < 25 cm kirmizi. UART'ta cm degeri. */
    while (1) {
        mesafe = MesafeOlc();
        if (mesafe > 50)              LedYak(D_ILERI);
        else if (mesafe >= ENGEL_CM)  LedYak(D_TARA);
        else                          LedYak(D_GERI);
        KayitMesafe(mesafe);          /* ornek satir: M,17,1740,30 */
        Delay_ms(200);
    }
#endif

#ifdef MOD_TEST_SERVO
    /* 3. TEST: servo sag (30) - orta (90) - sol (150) gezer. */
    while (1) {
        ServoAci(SERVO_SAG);  Delay_ms(700);
        ServoAci(SERVO_ORTA); Delay_ms(700);
        ServoAci(SERVO_SOL);  Delay_ms(700);
        ServoAci(SERVO_ORTA); Delay_ms(700);
    }
#endif

#ifdef MOD_ROBOT
    while (1) {
        /* Buton: baslat / durdur */
        if (ButonGercektenBasildi()) {
            calisiyor = !calisiyor;
            if (!calisiyor) { Dur(); durum = D_BEKLE; LedYak(durum); }
            else            { durum = D_ILERI; }
        }
        if (!calisiyor) continue;

        /* 1. ALGILA */
        mesafe = MesafeOlc();

        /* 2. KARAR VER  +  3. HAREKET ET */
        if (mesafe > ENGEL_CM) {
            durum = D_ILERI;  LedYak(durum);
            Ileri();
        } else {
            Dur();
            if (mesafe < COK_YAKIN_CM) {
                durum = D_GERI;  LedYak(durum);
                Geri();  Delay_ms(GERI_MS);  Dur();
            }
            TaraVeDon();
        }

        KayitRobot();                 /* ornek satir: R,42,ILERI,90,145 */
    }
#endif
}