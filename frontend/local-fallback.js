/* eslint-disable no-console */
/**
 * Moteur de secours local côté client (PWA Offline / Serveur API indisponible).
 * Miroir exact des protocoles (fiches_reflexes.json), guides officiels,
 * classification multilingue (fallback.py) et génération du bilan (bilan.py).
 */
(function (global) {
  "use strict";

  const LOCAL_STATE_KEY = "secours_local_fallback_state";

  const EMERGENCY_DEFAULT = {
    samu: "141",
    protection_civile: "15",
    urgence_mobile: "112",
    consigne_appel: {
      fr: "Passez l'appel en haut-parleur tout en suivant les étapes.",
      en: "Put the call on speakerphone while following the steps.",
      ar: "شغّل مكبر الصوت أثناء متابعة الخطوات.",
      darija: "خدم haut-parleur ونتا متبع الخطوات.",
    },
  };

  const PROTOCOLS = [
    {
      scenario_id: "arret_cardiaque",
      title: {
        fr: "Arrêt cardiaque suspecté",
        en: "Suspected cardiac arrest",
        ar: "اشتباه في توقف القلب",
        darija: "شكّ في توقف القلب",
      },
      priorite: "vitale_immediate",
      steps: [
        {
          step_order: 1,
          instruction_short: {
            fr: "Appelez le 141 ou le 15 en haut-parleur et demandez un défibrillateur (DAE).",
            en: "Call 141 or 15 on speakerphone and ask someone to bring a defibrillator (AED).",
            ar: "اتصل بالرقم 141 أو 15 مع تشغيل مكبر الصوت واطلب إحضار جهاز إزالة الرجفان (DAE).",
            darija: "عيّط لـ 141 ولا 15 وخدم مكبّر الصوت (haut-parleur) وطلب يجيبو جهاز الصدمات (DAE).",
          },
          check_question: {
            fr: "L'appel aux secours est-il lancé en haut-parleur ?",
            en: "Is the emergency call active on speakerphone?",
            ar: "هل تم الاتصال بالإسعاف وتشغيل مكبر الصوت؟",
            darija: "واش عيّطتي للإسعاف وخدمتي haut-parleur؟",
          },
          bilan_field: "appel_lance",
        },
        {
          step_order: 2,
          instruction_short: {
            fr: "Secouez doucement les épaules et demandez fort : « Ça va ? Vous m'entendez ? ».",
            en: "Gently shake the shoulders and ask loudly: 'Are you okay? Can you hear me?'.",
            ar: "هزّ كتفيه بلطف واسأله بصوت مرتفع: «هل أنت بخير؟ هل تسمعني؟».",
            darija: "حركو بشوية من كتافو وسولو بصوت عالي: «واش لاباس؟ واش كتسمعني؟».",
          },
          check_question: {
            fr: "La personne réagit-elle ou répond-elle ?",
            en: "Does the person react or respond?",
            ar: "هل يستجيب الشخص أو يرد؟",
            darija: "واش الشخص كيتجاوب ولا كيجاوب؟",
          },
          bilan_field: "conscience",
        },
        {
          step_order: 3,
          instruction_short: {
            fr: "Regardez si le ventre/la poitrine se soulève et écoutez la respiration pendant 10 secondes maximum.",
            en: "Watch if the chest or belly rises and listen for normal breathing for no more than 10 seconds.",
            ar: "راقب ارتفاع البطن أو الصدر واستمع للتنفس لمدة 10 ثوانٍ كحد أقصى.",
            darija: "شوف واش كرشو ولا صدرو كيطلع ويهبط وتصنّت للتنفس مدة 10 ثواني ماكسيموم.",
          },
          check_question: {
            fr: "La personne respire-t-elle normalement ?",
            en: "Is the person breathing normally?",
            ar: "هل يتنفس الشخص بشكل طبيعي؟",
            darija: "واش الشخص كيتنفس مزيان؟",
          },
          bilan_field: "respiration",
          transitions: {
            on_yes: {
              switch_scenario: "inconscience_pls",
              step: 2,
              notice_key: "switch_to_pls",
            },
          },
        },
        {
          step_order: 4,
          instruction_short: {
            fr: "Allongez-la sur le dos sur un plan dur, placez vos mains au centre du thorax et commencez à appuyer fort et vite.",
            en: "Lay them flat on their back on a firm surface, place your hands in the center of the chest, and push hard and fast.",
            ar: "مدده على ظهره فوق سطح صلب، ضع يديك في وسط الصدر وابدأ بالضغط بقوة وبسرعة.",
            darija: "مدّو على ظهرو فوق أرض قاصحة، حط يديك فوسط الصدر وبدا تضغط بالجهد وبزربة.",
          },
          check_question: {
            fr: "Les compressions thoraciques ont-elles commencé ?",
            en: "Have chest compressions started?",
            ar: "هل بدأت الضغطات الصدرية؟",
            darija: "واش بديتي الضغط على الصدر؟",
          },
          bilan_field: "rcp_demarree",
        },
      ],
    },
    {
      scenario_id: "hemorragie_externe",
      title: {
        fr: "Hémorragie externe abondante",
        en: "Severe external bleeding",
        ar: "نزيف خارجي حاد",
        darija: "نزيف خارجي كثير",
      },
      priorite: "vitale_immediate",
      steps: [
        {
          step_order: 1,
          instruction_short: {
            fr: "Appuyez fermement avec votre main (ou un linge propre) directement sur la plaie qui saigne.",
            en: "Press firmly with your hand (or a clean cloth) directly onto the bleeding wound.",
            ar: "اضغط بقوة بيدك (أو بقطعة قماش نظيفة) مباشرة على الجرح النازف.",
            darija: "ضغط مزيان بيدك (ولا بثوب نقي) نيشان فوق الجرحة اللي كتسيل بالدم.",
          },
          check_question: {
            fr: "Exercez-vous une pression ferme et continue sur la plaie ?",
            en: "Are you applying firm, continuous pressure on the wound?",
            ar: "هل تضغط بقوة وباستمرار على الجرح؟",
            darija: "واش نتا ضاغط مزيان وبلا ما تحبس على الجرحة؟",
          },
          bilan_field: "compression_active",
        },
        {
          step_order: 2,
          instruction_short: {
            fr: "Passez en haut-parleur et appelez le 141 ou le 15 en précisant l'abondance du saignement.",
            en: "Switch to speakerphone and call 141 or 15, specifying how heavy the bleeding is.",
            ar: "شغّل مكبر الصوت واتصل بالرقم 141 أو 15 مع توضيح غزارة النزيف.",
            darija: "خدم haut-parleur وعيّط لـ 141 ولا 15 وقول ليهم باللي كاين نزيف كثير.",
          },
          check_question: {
            fr: "Les secours sont-ils alertés ?",
            en: "Have emergency services been alerted?",
            ar: "هل تم إبلاغ الإسعاف؟",
            darija: "واش علمتي الإسعاف؟",
          },
          bilan_field: "appel_lance",
        },
        {
          step_order: 3,
          instruction_short: {
            fr: "Maintenez la pression sans retirer le linge même s'il est imbibé de sang ; ajoutez un autre tissu par-dessus si besoin.",
            en: "Keep pressing without removing the cloth even if soaked with blood; add another cloth on top if needed.",
            ar: "حافظ على الضغط دون إزالة القماش حتى لو تشبّع بالدم؛ أضف قطعة قماش أخرى فوقه إذا لزم الأمر.",
            darija: "بقى ضاغط بلا ما تحيّد الثوب واخا يعمر بالدم؛ زيد ثوب آخر فوقو إلا احتاجيتي.",
          },
          check_question: {
            fr: "Le saignement diminue-t-il ou reste-t-il abondant ?",
            en: "Is the bleeding slowing down or still heavy?",
            ar: "هل يخف النزيف أم لا يزال غزيراً؟",
            darija: "واش الدم بدا كينقص ولا باقي كيسيل بزاف؟",
          },
          bilan_field: "saignement_controle",
        },
      ],
    },
    {
      scenario_id: "etouffement_obstruction",
      title: {
        fr: "Obstruction des voies aériennes (étouffement)",
        en: "Airway obstruction (choking)",
        ar: "انسداد مجرى الهواء (اختناق)",
        darija: "اختناق (حصلت ليه شي حاجة فالحلق)",
      },
      priorite: "vitale_immediate",
      steps: [
        {
          step_order: 1,
          instruction_short: {
            fr: "Demandez à la personne si elle peut parler, crier ou tousser efficacement.",
            en: "Ask the person if they can speak, shout, or cough effectively.",
            ar: "اسأل الشخص عما إذا كان يستطيع الكلام أو الصراخ أو السعال بفعالية.",
            darija: "سول الشخص واش يقدر يهضر، يغوت ولا يكحب مزيان.",
          },
          check_question: {
            fr: "Peut-elle parler ou tousser franchement ?",
            en: "Can they speak or cough forcefully?",
            ar: "هل يستطيع الكلام أو السعال بوضوح؟",
            darija: "واش كيقدر يهضر ولا يكحب مزيان؟",
          },
          bilan_field: "peut_parler_ou_tousser",
          transitions: {
            on_yes: {
              complete: true,
              notice_key: "partial_obstruction",
            },
          },
        },
        {
          step_order: 2,
          instruction_short: {
            fr: "Penchez-la en avant et donnez jusqu'à 5 claques fermes dans le dos, entre les omoplates, avec le talon de la main.",
            en: "Lean them forward and give up to 5 firm back blows between the shoulder blades using the heel of your hand.",
            ar: "أمله إلى الأمام ووجّه له ما يصل إلى 5 ضربات قوية على الظهر بين لوحي الكتف بكعب اليد.",
            darija: "ميّلو للقدام وعطيه حتى لـ 5 ضربات قاصحين فالظهر بين الكتاف بكف يدك.",
          },
          check_question: {
            fr: "L'obstruction a-t-elle été levée après les claques dans le dos ?",
            en: "Was the obstruction cleared after the back blows?",
            ar: "هل زال الانسداد بعد الضربات على الظهر؟",
            darija: "واش خرجات ديك الحاجة من بعد الضربات فالظهر؟",
          },
          bilan_field: "objet_expulse",
          transitions: {
            on_yes: {
              complete: true,
              notice_key: "obstruction_cleared",
            },
          },
        },
        {
          step_order: 3,
          instruction_short: {
            fr: "Si rien ne sort, placez-vous derrière elle et effectuez des compressions abdominales (ou thoraciques si grossesse/obésité).",
            en: "If nothing comes out, stand behind them and perform abdominal thrusts (or chest thrusts if pregnant or obese).",
            ar: "إذا لم يخرج شيء، قف خلفه وقم بضغطات بطنية (أو صدرية في حالة الحمل أو السمنة).",
            darija: "إلا ما خرج والو، وقف موراه ودير ضغطات فالكرش (ولا فالصدر إلا كانت مرا حاملة ولا شخص سمين).",
          },
          check_question: {
            fr: "Avez-vous réalisé les compressions et la personne respire-t-elle mieux ?",
            en: "Have you performed the thrusts and is the person breathing better?",
            ar: "هل قمت بالضغطات وهل يتنفس الشخص بشكل أفضل؟",
            darija: "واش درتي الضغطات والشخص ولا كيتنفس حسن؟",
          },
          bilan_field: "compressions_effectuees",
        },
      ],
    },
    {
      scenario_id: "inconscience_pls",
      title: {
        fr: "Perte de connaissance avec respiration",
        en: "Unconsciousness with normal breathing",
        ar: "فقدان الوعي مع وجود تنفس",
        darija: "فقدان الوعي ولكن كيتنفس",
      },
      priorite: "vitale_ou_grave",
      steps: [
        {
          step_order: 1,
          instruction_short: {
            fr: "Vérifiez si la personne réagit à la voix et à une stimulation simple, puis observez sa respiration.",
            en: "Check if the person responds to your voice and gentle touch, then observe their breathing.",
            ar: "تحقق مما إذا كان الشخص يستجيب للصوت واللمس الخفيف، ثم راقب تنفسه.",
            darija: "تأكد واش الشخص كيتجاوب مع الصوت والحركة الخفيفة، ومن بعد راقب التنفس ديالو.",
          },
          check_question: {
            fr: "Est-elle toujours inconsciente mais respire-t-elle bien ?",
            en: "Are they still unconscious while breathing normally?",
            ar: "هل لا يزال فاقداً للوعي لكنه يتنفس بشكل جيد؟",
            darija: "واش باقي فاقد الوعي ولكن كيتنفس مزيان؟",
          },
          bilan_field: "respiration",
          transitions: {
            on_no: {
              switch_scenario: "arret_cardiaque",
              step: 1,
              notice_key: "switch_to_cardiac_arrest",
            },
          },
        },
        {
          step_order: 2,
          instruction_short: {
            fr: "Tournez-la délicatement sur le côté en position latérale de sécurité (PLS) tout en maintenant la tête alignée.",
            en: "Gently roll them onto their side into the recovery position while keeping the head aligned.",
            ar: "اقلبه بلطف على جانبه في وضعية الإفاقة الجانبية (PLS) مع الحفاظ على استقامة الرأس.",
            darija: "قلبو بشوية على جنبو فوضعية الأمان (PLS) وحافظ على راسو مقاد.",
          },
          check_question: {
            fr: "La position latérale de sécurité est-elle en place ?",
            en: "Is the person placed in the recovery position?",
            ar: "هل تم وضع الشخص في وضعية الإفاقة الجانبية؟",
            darija: "واش حطيتيه على جنبو فوضعية الأمان؟",
          },
          bilan_field: "pls_realisee",
        },
        {
          step_order: 3,
          instruction_short: {
            fr: "Appelez le 141 ou le 15 en haut-parleur et surveillez la respiration jusqu'à l'arrivée des secours.",
            en: "Call 141 or 15 on speakerphone and monitor breathing until emergency services arrive.",
            ar: "اتصل بالرقم 141 أو 15 مع تشغيل مكبر الصوت وراقب التنفس حتى وصول الإسعاف.",
            darija: "عيّط لـ 141 ولا 15 وخدم haut-parleur وبقى مراقب التنفس حتى يوصل الإسعاف.",
          },
          check_question: {
            fr: "L'appel est-il passé et la respiration reste-t-elle visible ?",
            en: "Has the call been made and is breathing still visible?",
            ar: "هل تم الاتصال وهل لا يزال التنفس ملحوظاً؟",
            darija: "واش دوزتي المكالمة وباقي كيبان ليك كيتنفس؟",
          },
          bilan_field: "appel_lance",
        },
      ],
    },
    {
      scenario_id: "brulure_grave",
      title: {
        fr: "Brûlure grave (thermique ou chimique)",
        en: "Severe burn (thermal or chemical)",
        ar: "حرق خطير (حراري أو كيميائي)",
        darija: "حرقة خطيرة (بالعافية ولا بمادة كيميائية)",
      },
      priorite: "grave_a_surveiller",
      steps: [
        {
          step_order: 1,
          instruction_short: {
            fr: "Éloignez le danger (coupez le courant/gaz si besoin) et arrosez la brûlure à l'eau tempérée (pas glacée) sans coller de vêtement.",
            en: "Remove the danger (shut off power/gas if needed) and cool the burn with lukewarm (not icy) running water.",
            ar: "أبعد مصدر الخطر (اقطع الكهرباء أو الغاز عند الحاجة) وبرد الحرق بماء فاتر (غير مثلج) دون نزع الملابس الملتصقة.",
            darija: "بعّد الخطر (قطع الضو ولا البوطة إلا لزم) وبرد البلاصة المحروقة بالماء دافي شوية (ماشي مثلج) وبلا ما تحيد الحوايج اللاصقين.",
          },
          check_question: {
            fr: "Le refroidissement à l'eau tempérée a-t-il commencé ?",
            en: "Has cooling with lukewarm water started?",
            ar: "هل بدأ التبريد بالماء الفاتر؟",
            darija: "واش بديتي كتبرد الحرقة بالماء؟",
          },
          bilan_field: "refroidissement_eau",
        },
        {
          step_order: 2,
          instruction_short: {
            fr: "Appelez le 141 ou le 15 en précisant l'origine de la brûlure (feu, eau chaude, produit chimique, électricité).",
            en: "Call 141 or 15 and specify the cause of the burn (fire, hot water, chemical, electricity).",
            ar: "اتصل بالرقم 141 أو 15 مع تحديد سبب الحرق (نار، ماء ساخن، مادة كيميائية، كهرباء).",
            darija: "عيّط لـ 141 ولا 15 وقول ليهم شنو سبب الحرقة (عافية، ماء طايب، برودوي، ولا ضو).",
          },
          check_question: {
            fr: "Les secours sont-ils informés de la cause et de la zone touchée ?",
            en: "Have emergency services been informed of the cause and affected area?",
            ar: "هل تم إبلاغ الإسعاف بسبب الحرق والمنطقة المصابة؟",
            darija: "واش علمتي الإسعاف بالسبب والبلاصة اللي تحرقات؟",
          },
          bilan_field: "appel_lance",
        },
        {
          step_order: 3,
          instruction_short: {
            fr: "Ne percez aucune cloque, n'appliquez ni corps gras ni coton, et maintenez la personne au chaud hors de la zone brûlée.",
            en: "Do not pop any blisters, do not apply grease or cotton, and keep the person warm away from the burned area.",
            ar: "لا تثقب الفقاعات، ولا تضع أي مواد دهنية أو قطن، وحافظ على دفء المصاب بعيداً عن منطقة الحرق.",
            darija: "ما تثقبش النبّالات، ما دير لا زيت لا زبدة لا قطن، وغطي الشخص باش ما يبردش بعيد على البلاصة المحروقة.",
          },
          check_question: {
            fr: "La zone brûlée est-elle protégée sans produit ni vêtement collé ?",
            en: "Is the burned area protected without creams or stuck clothing?",
            ar: "هل المنطقة المحروقة محمية دون وضع أي منتج أو ملابس ملتصقة؟",
            darija: "واش البلاصة المحروقة محمية بلا ما تدهنها بوالو؟",
          },
          bilan_field: "vetements_retires",
        },
      ],
    },
    {
      scenario_id: "malaise_douleur_thoracique",
      title: {
        fr: "Malaise ou douleur thoracique",
        en: "Sudden illness or chest pain",
        ar: "وعكة صحية أو ألم في الصدر",
        darija: "سخفة ولا حريق فالصدر",
      },
      priorite: "grave_a_surveiller",
      steps: [
        {
          step_order: 1,
          instruction_short: {
            fr: "Installez la personne immédiatement dans la position où elle se sent le moins gênée (souvent demi-assise) et desserrez ce qui gêne.",
            en: "Place the person immediately in the most comfortable position (often half-sitting) and loosen tight clothing.",
            ar: "أجلس الشخص فوراً في الوضعية التي تريحه أكثر (غالباً نصف جالس) وفكّ الملابس الضيقة.",
            darija: "جلس الشخص دابا فالوضعية اللي كيرتاح فيها (غالبا نص جلسة) ورخف ليه الحوايج المزيرين.",
          },
          check_question: {
            fr: "La personne est-elle installée au repos sans effort à fournir ?",
            en: "Is the person resting comfortably without exerting effort?",
            ar: "هل الشخص في وضعية راحة دون بذل أي مجهود؟",
            darija: "واش الشخص مرتاح ومريح بلا ما يدير حتى مجهود؟",
          },
          bilan_field: "position_repos",
        },
        {
          step_order: 2,
          instruction_short: {
            fr: "Appelez le 141 ou le 15 en haut-parleur et décrivez la douleur (poitrine, bras, mâchoire, essoufflement, sueurs).",
            en: "Call 141 or 15 on speakerphone and describe the pain (chest, arm, jaw, shortness of breath, sweating).",
            ar: "اتصل بالرقم 141 أو 15 مع تشغيل مكبر الصوت وصف الألم (الصدر، الذراع، الفك، ضيق التنفس، التعرق).",
            darija: "عيّط لـ 141 ولا 15 وخدم haut-parleur ووصف ليهم الحريق (الصدر، اليد، الفك، ضيق التنفس، العرق).",
          },
          check_question: {
            fr: "L'appel médical est-il en cours avec la description des symptômes ?",
            en: "Is the medical call underway with symptom details provided?",
            ar: "هل المكالمة الطبية جارية مع وصف الأعراض؟",
            darija: "واش كتهضر مع الطبيب ووصفتي ليه الأعراض؟",
          },
          bilan_field: "appel_lance",
        },
        {
          step_order: 3,
          instruction_short: {
            fr: "Gardez la personne calme, ne lui donnez rien à boire ou manger sans avis médical, et surveillez sa conscience et sa respiration.",
            en: "Keep the person calm, do not give food or drink without medical advice, and monitor consciousness and breathing.",
            ar: "حافظ على هدوء الشخص، لا تعطه أي طعام أو شراب دون استشارة طبية، وراقب وعيه وتنفسه.",
            darija: "خلي الشخص مهدّن، ما تعطيه لا ما ياكل لا ما يشرب بلا إذن الطبيب، وبقى مراقب الوعي والتنفس ديالو.",
          },
          check_question: {
            fr: "Reste-t-elle consciente et alerte pendant l'attente des secours ?",
            en: "Do they remain conscious and alert while waiting for emergency services?",
            ar: "هل لا يزال واعياً ومنتبهاً أثناء انتظار الإسعاف؟",
            darija: "واش باقي فايق وواعي بين ما وصل الإسعاف؟",
          },
          bilan_field: "conscience",
        },
      ],
    },
  ];

  const OFFICIAL_DOCS = [
    {
      source: "ERC Guidelines 2021 / PSC1 — Arrêt cardiaque",
      scenario_id: "arret_cardiaque",
      keywords: ["rcp", "massage", "cardiaque", "compressions", "dae", "defibrillateur", "profondeur", "rythme", "100", "120", "cpr", "chest", "aed"],
      content: {
        fr: "Compressions thoraciques : 100 à 120 par minute, profondeur de 5 à 6 cm au centre du thorax, en laissant la poitrine remonter complètement entre chaque appui. Dès qu'un DAE arrive, allumez-le et suivez ses instructions vocales sans interrompre le massage.",
        en: "Chest compressions: push 5 to 6 cm deep at the center of the chest at 100–120/min, allowing full chest recoil. As soon as an AED arrives, turn it on and follow voice prompts without delaying compressions.",
        ar: "الضغطات الصدرية: من 100 إلى 120 ضغطة في الدقيقة بعمق 5 إلى 6 سم في منتصف الصدر مع السماح بارتداد الصدر بالكامل. عند وصول جهاز إزالة الرجفان (DAE)، شغّله واتبع تعليماته الصوتية فوراً.",
        darija: "الضغط على الصدر: 100 حتى لـ 120 ضغطة فالدقيقة، بعمق 5 حتى لـ 6 سنتيم فوسط الصدر وخلي الصدر يرجع بين كل ضغطة. غير يوصل جهاز DAE شعلو وتبع الهضرة ديالو.",
      },
    },
    {
      source: "PSC1 Protection Civile — Hémorragie externe",
      scenario_id: "hemorragie_externe",
      keywords: ["saignement", "sang", "garrot", "compression", "pansement", "tissu", "imbiber", "bleeding", "tourniquet", "dem", "نزيف", "دم"],
      content: {
        fr: "Maintenez une compression manuelle ferme et continue. Ne retirez jamais le premier linge même s'il est imbibé de sang : ajoutez un second tissu par-dessus. Un garrot n'est posé qu'en dernier recours sur un membre si la compression directe est impossible ou inefficace, sur consigne du 141/15.",
        en: "Maintain firm, continuous direct pressure. Never remove the first soaked cloth: add another clean cloth on top. A tourniquet is a last resort on a limb only if direct pressure fails or is impossible, ideally guided by 141/15.",
        ar: "حافظ على ضغط مباشر قوي ومستمر. لا تزل قطعة القماش الأولى حتى لو تشبعت بالدم، بل أضف قطعة أخرى فوقها. لا يُستخدم العاصبة (الرباط) إلا كملاذ أخير على الطرف إذا فشل الضغط المباشر.",
        darija: "بقى ضاغط مزيان وبلا ما تحيد الثوب الأول واخا يعمر بالدم، زيد غير ثوب آخر فوقو. الرباط (garrot) ما كيدارش إلا إلا ما نفعش الضغط ومع توجيه الطبيب.",
      },
    },
    {
      source: "PSC1 / Croix-Rouge — Obstruction des voies aériennes",
      scenario_id: "etouffement_obstruction",
      keywords: ["etouffement", "heimlich", "claques", "enceinte", "obese", "bebe", "nourrisson", "tousser", "choking", "pregnant", "infant", "اختناق", "حامل", "رضيع"],
      content: {
        fr: "Si la personne tousse efficacement, encouragez-la à tousser sans taper dans le dos. Chez la femme enceinte ou la personne obèse, remplacez les compressions abdominales par des compressions thoraciques. Chez le nourrisson (< 1 an), alternez 5 claques dans le dos et 5 compressions thoraciques à deux doigts.",
        en: "If the person coughs forcefully, encourage coughing without back blows. For pregnant or obese victims, replace abdominal thrusts with chest thrusts. For infants (< 1 year), alternate 5 back blows and 5 two-finger chest thrusts.",
        ar: "إذا كان الشخص يسعل بفعالية، شجعه على السعال دون ضربه على الظهر. لدى الحامل أو البدين، استبدل الضغطات البطنية بضغطات صدرية. للرضيع أقل من سنة، بدّل بين 5 ضربات على الظهر و5 ضغطات صدرية بإصبعين.",
        darija: "إلا كان كيكحب مزيان خليه يكحب بلا ضرب فالظهر. للمرا الحاملة ولا الشخص السمين دير الضغطات فالصدر ماشي فالكرش. للرضيع قل من عام، دير 5 ضربات خفاف فالظهر و5 ضغطات بجوج صباع فالصدر.",
      },
    },
    {
      source: "PSC1 Protection Civile — Position Latérale de Sécurité",
      scenario_id: "inconscience_pls",
      keywords: ["pls", "inconscient", "cote", "respiration", "vomissement", "recovery", "position", "فاقد الوعي", "وضعية الأمان"],
      content: {
        fr: "La PLS garde les voies aériennes libres et évite l'étouffement en cas de vomissements. Tournez la victime d'un bloc sur le côté, bouche légèrement ouverte vers le sol, et vérifiez sa respiration toutes les minutes jusqu'à l'arrivée des secours.",
        en: "The recovery position keeps the airway open and prevents choking on vomit. Roll the person gently onto their side, tilt the mouth slightly downward, and check breathing every minute until EMS arrives.",
        ar: "وضعية الإفاقة الجانبية (PLS) تحافظ على مجرى الهواء مفتوحاً وتمنع الاختناق بالقيء. اقلب المصاب بلطف على جانبه مع إمالة الفم قليلاً نحو الأرض وراقب تنفسه كل دقيقة.",
        darija: "وضعية الأمان (PLS) كتخلي مجرى التنفس محلول وكتمنع الخناق إلا تقيأ. قلبو بشوية على جنبو وخلي فمو مايل شوية للأرض وبقى كتراقب التنفس كل دقيقة.",
      },
    },
    {
      source: "Croix-Rouge / SFMU — Brûlures graves",
      scenario_id: "brulure_grave",
      keywords: ["brulure", "eau", "cloque", "vetement", "chimique", "electrique", "glace", "creme", "burn", "blister", "حرق", "ماء", "7er9a"],
      content: {
        fr: "Arrosez immédiatement à l'eau tempérée (15–25 °C) pendant au moins 15 minutes pour stopper la propagation thermique. N'utilisez jamais d'eau glacée, de beurre, d'huile ou de dentifrice, ne percez pas les cloques et ne retirez pas les vêtements collés à la peau.",
        en: "Cool immediately with lukewarm water (15–25°C) for at least 15 minutes. Never apply ice, butter, oil, or toothpaste, do not pop blisters, and do not pull off clothing stuck to the skin.",
        ar: "برّد الحرق فوراً بماء فاتر (15–25 درجة) لمدة لا تقل عن 15 دقيقة. لا تستخدم الماء المثلج أو الزبدة أو الزيت أو معجون الأسنان، ولا تثقب الفقاعات ولا تنزع الملابس الملتصقة.",
        darija: "برّد الحرقة دابا بالماء دافي شوية (ماشي مثلج) لمدة 15 دقيقة على الأقل. ما دير لا ثلج لا زبدة لا زيت لا معجون سنان، ما تثقبش النبالات وما تحيدش الحوايج اللاصقين.",
      },
    },
    {
      source: "SAMU / ESC — Malaise et douleur thoracique",
      scenario_id: "malaise_douleur_thoracique",
      keywords: ["poitrine", "coeur", "infarctus", "malaise", "bras", "machoire", "boire", "medicament", "chest", "pain", "الصدر", "حريق"],
      content: {
        fr: "Toute douleur thoracique brutale ou oppressante doit être évaluée par le médecin régulateur (141/15). Laissez la personne au repos strict (position demi-assise), ne lui donnez ni à boire ni à manger, et ne donnez aucun médicament sans accord médical.",
        en: "Any sudden or crushing chest pain must be assessed by the 141/15 emergency physician. Keep the person at complete rest (half-sitting), give no food or drink, and give no medication without medical approval.",
        ar: "أي ألم مفاجئ أو ضاغط في الصدر يجب تقييمه من طرف طبيب الطوارئ (141/15). أبقِ الشخص في راحة تامة (نصف جالس) ولا تعطه أي طعام أو شراب أو دواء دون إذن طبي.",
        darija: "أي حريق مفاجئ فالصدر خاص يقيمو الطبيب ديال 141/15. خلي الشخص فوضعية راحة (نص جلسة)، ما تعطيه لا ما ياكل لا ما يشرب ولا حتى دوا بلا إذن الطبيب.",
      },
    },
    {
      source: "PSC1 Protection Civile — Traumatisme / Fracture",
      scenario_id: "traumatisme_fracture",
      keywords: ["fracture", "casse", "cassé", "os", "entorse", "chute", "tombe", "tombé", "cheville", "bras", "jambe", "dos", "cou", "broken", "fall", "كسر", "سقوط", "طاح", "تهرس"],
      content: {
        fr: "En cas de suspicion de fracture ou de chute grave, ne déplacez pas la victime (sauf danger immédiat). Immobilisez le membre sans tenter de le remettre en place, appliquez du froid (linge entre la glace et la peau) et appelez le 141 ou le 15.",
        en: "If a fracture or serious fall is suspected, do not move the victim unless there is immediate danger. Immobilize the limb without trying to realign it, apply a cold pack wrapped in cloth, and call 141 or 15.",
        ar: "عند الاشتباه في كسر أو سقوط خطير، لا تحرك المصاب إلا عند وجود خطر فوري. ثبّت الطرف دون محاولة إرجاعه لمكانه، ضع كمادة باردة ملفوفة بقماش، واتصل بـ 141 أو 15.",
        darija: "إلا شكيتي فكسر ولا طيحة قاصحة، ما تحركش المصاب إلا إلا كان شي خطر قريب. ثبّت اليد ولا الرجل بلا ما تحاول تقادها، دير الثلج فثوب وعيّط لـ 141 ولا 15.",
      },
    },
    {
      source: "PSC1 / Croix-Rouge — Convulsions / Crise d'épilepsie",
      scenario_id: "convulsion",
      keywords: ["convulsion", "epilepsie", "épilepsie", "tremble", "crise", "spasme", "seizure", "تشنج", "صرع", "كيترعد"],
      content: {
        fr: "Pendant une crise convulsive, ne retenez pas les mouvements et ne mettez rien dans la bouche. Éloignez les objets dangereux, protégez la tête avec un vêtement plié, chronométrez la crise et placez en PLS dès que les secousses s'arrêtent. Appelez le 141/15.",
        en: "During a seizure, do not restrain movements or put anything in the mouth. Clear nearby objects, cushion the head, time the seizure, place in recovery position once jerking stops, and call 141/15.",
        ar: "أثناء نوبة التشنج، لا تقيد حركة المصاب ولا تضع أي شيء في فمه. أبعد الأجسام الخطرة، احمِ الرأس، احسب مدة النوبة، ضعه في وضعية الإفاقة بعد توقف التشنج، واتصل بـ 141/15.",
        darija: "وقت النوبة، ما تشدّوش وما تحط والو ففمو. بعّد الحوايج اللي يضروه، حمي راسو، حسب الوقت، وملي يوقف حطو فوضعية الأمان وعيّط لـ 141/15.",
      },
    },
    {
      source: "Croix-Rouge / Centre Antipoison — Intoxication",
      scenario_id: "intoxication",
      keywords: ["poison", "intoxication", "javel", "medicament", "médicament", "avale", "avalé", "toxique", "gaz", "monoxyde", "تسمم", "دواء", "جافيل", "غاز"],
      content: {
        fr: "En cas d'intoxication (produit ménager, médicament, gaz), ne faites pas vomir et ne donnez rien à boire. Aérez la pièce si gaz, gardez l'emballage du produit et appelez immédiatement le 141 ou le centre antipoison.",
        en: "In case of poisoning (chemical, medication, gas), do not induce vomiting and give nothing to drink. Ventilate if gas is suspected, keep the container, and call 141 or poison control immediately.",
        ar: "في حالة التسمم (مواد تنظيف، أدوية، غاز)، لا تجبر المصاب على القيء ولا تعطه أي شراب. هوِّ المكان إذا كان غازاً، احتفظ بعلبة المادة واتصل فوراً بـ 141.",
        darija: "إلا كان تسمم (جافيل، دوا، غاز)، ما تخليهش يتقيأ وما تعطيه ما يشرب. حل الشراجم إلا كان الغاز، احتفظ بالقرعة وعيّط دابا لـ 141.",
      },
    },
  ];

  const UI_MESSAGES = {
    ask_scenario: {
      fr: "Quel est le problème principal (arrêt cardiaque, saignement abondant, étouffement, inconscience, brûlure ou douleur thoracique) ?",
      en: "What is the main emergency (cardiac arrest, heavy bleeding, choking, unconsciousness, burn, or chest pain)?",
      ar: "ما هي الحالة الطارئة الرئيسية (توقف القلب، نزيف حاد، اختناق، فقدان الوعي، حرق، أو ألم في الصدر)؟",
      darija: "شنو واقع بالضبط (توقف القلب، نزيف كثير، اختناق، فقدان الوعي، حرقة، ولا حريق فالصدر)؟",
    },
    triage_clarify: {
      fr: "Pour mieux vous orienter, précisez s'il y a d'autres signes : perte de connaissance, difficulté à parler/respirer, faiblesse d'un côté ou traumatisme ?",
      en: "To guide you better, are there other symptoms: loss of consciousness, trouble speaking/breathing, weakness on one side, or trauma?",
      ar: "لتوجيهك بشكل أفضل، هل هناك أعراض أخرى: فقدان الوعي، صعوبة في الكلام أو التنفس، ضعف في أحد الجانبين، أو صدمة؟",
      darija: "باش نوجهك مزيان، واش كاين شي علامات أخرى: فقدان الوعي، صعوبة فالهضرة ولا التنفس، فشل فشي جهة، ولا ضربة؟",
    },
    triage_no_info: {
      fr: "Je n'ai pas de protocole spécifique pour cette situation. S'il s'agit d'une urgence vitale, choisissez l'un des 6 cas ci-dessous ou appelez le 141 / 15.",
      en: "I do not have a specific protocol for this situation. If it is an emergency, choose one of the 6 cases below or call 141 / 15.",
      ar: "ليس لدي بروتوكول محدد لهذه الحالة. إذا كانت حالة طارئة، اختر إحدى الحالات الست أدناه أو اتصل بـ 141 / 15.",
      darija: "ما عنديش بروتوكول خاص بهاد الحالة. إلا كانت حالة مستعجلة، ختار وحدة من الحالات الستة لتحت ولا عيّط لـ 141 / 15.",
    },
    protocol_done: {
      fr: "Protocole terminé pour cette séquence. Maintenez l'aide et restez en ligne avec le 141 ou le 15.",
      en: "Protocol completed for this sequence. Continue assisting and stay on the line with 141 or 15.",
      ar: "انتهت خطوات هذا البروتوكول. استمر في المساعدة وابقَ على الخط مع 141 أو 15.",
      darija: "سالاو الخطوات ديال هاد الحالة. كمل المساعدة وبقى فالخط مع 141 ولا 15.",
    },
    ask_responders: {
      fr: "Les secours sont-ils en route ou arrivés ?",
      en: "Are emergency services on the way or on scene?",
      ar: "هل الإسعاف في الطريق أو وصل؟",
      darija: "واش الإسعاف فالطريق ولا وصلو؟",
    },
    no_diagnosis_notice: {
      fr: "Je ne peux pas poser de diagnostic sur la cause médicale. Appliquez d'abord le geste de secours ci-dessous et signalez-le au médecin du 141.",
      en: "I cannot diagnose the medical cause. Follow the first-aid step below first and report it to the 141 emergency doctor.",
      ar: "لا أستطيع تشخيص السبب الطبي. طبّق خطوة الإسعاف أدناه أولاً وأبلغ طبيب الطوارئ على 141.",
      darija: "ما نقدرش نشخّص السبب الطبي. دير أولاً حركة الإسعاف اللي لتحت وقولها للطبيب ديال 141.",
    },
    switch_to_pls: {
      fr: "La personne respire normalement : passage au protocole Position Latérale de Sécurité (PLS).",
      en: "The person is breathing normally: switching to the recovery position protocol.",
      ar: "الشخص يتنفس بشكل طبيعي: الانتقال إلى بروتوكول وضعية الإفاقة الجانبية (PLS).",
      darija: "الشخص كيتنفس مزيان: غادي ندوزو لبروتوكول وضعية الأمان (PLS).",
    },
    switch_to_cardiac_arrest: {
      fr: "Respiration absente ou anormale : bascule immédiate vers le protocole Arrêt cardiaque.",
      en: "No normal breathing: switching immediately to the Cardiac Arrest protocol.",
      ar: "لا يوجد تنفس طبيعي: الانتقال الفوري إلى بروتوكول توقف القلب.",
      darija: "ما كيتنفسش مزيان: غادي ندوزو دابا لبروتوكول توقف القلب.",
    },
    partial_obstruction: {
      fr: "Obstruction partielle : encouragez la personne à tousser sans taper dans le dos, et surveillez sa respiration. Appelez le 141 ou le 15 si son état s'aggrave.",
      en: "Partial obstruction: encourage the person to keep coughing without giving back blows, and monitor breathing. Call 141 or 15 if it worsens.",
      ar: "انسداد جزئي: شجّع الشخص على السعال دون ضربه على الظهر، وراقب تنفسه. اتصل بـ 141 أو 15 إذا ساءت حالته.",
      darija: "اختناق خفيف: خليه يكحب بلا ما تضربو فالظهر، وبقى مراقب التنفس ديالو. عيّط لـ 141 ولا 15 إلا تزيرت الحالة.",
    },
    obstruction_cleared: {
      fr: "L'obstruction est levée : inutile de faire les compressions abdominales. Surveillez la respiration et demandez un avis médical au 141 ou 15.",
      en: "The airway is clear: no abdominal thrusts are needed. Monitor breathing and seek medical advice from 141 or 15.",
      ar: "تم فتح مجرى الهواء: لا حاجة للضغطات البطنية. راقب التنفس واطلب استشارة طبية عبر 141 أو 15.",
      darija: "تفتح مجرى التنفس: ما كاين لاش تدير الضغطات فالكرش. بقى مراقب التنفس وسول الطبيب فـ 141 ولا 15.",
    },
  };

  const FIELD_LABELS = {
    appel_lance: { fr: "Appel secours (141/15)", en: "Emergency call (141/15)", ar: "الاتصال بالإسعاف", darija: "عيّطنا للإسعاف" },
    conscience: { fr: "Conscience / réaction", en: "Consciousness", ar: "الوعي والاستجابة", darija: "الوعي" },
    respiration: { fr: "Respiration normale", en: "Normal breathing", ar: "التنفس الطبيعي", darija: "التنفس" },
    rcp_demarree: { fr: "Compressions thoraciques (RCP)", en: "Chest compressions (CPR)", ar: "الضغطات الصدرية (RCP)", darija: "الضغط على الصدر" },
    compression_active: { fr: "Compression sur la plaie", en: "Direct pressure", ar: "الضغط على الجرح", darija: "الضغط على الجرحة" },
    saignement_controle: { fr: "Saignement diminué/contrôlé", en: "Bleeding controlled", ar: "تحسن النزيف", darija: "النزيف نقص" },
    peut_parler_ou_tousser: { fr: "Peut parler ou tousser", en: "Can speak or cough", ar: "يستطيع الكلام/السعال", darija: "كيقدر يهضر/يكحب" },
    objet_expulse: { fr: "Obstruction levée", en: "Obstruction cleared", ar: "زال الانسداد", darija: "خرجات الحاجة" },
    compressions_effectuees: { fr: "Compressions effectuées", en: "Thrusts performed", ar: "الضغطات البطنية/الصدرية", darija: "الضغطات تدارت" },
    pls_realisee: { fr: "Position latérale (PLS)", en: "Recovery position", ar: "وضعية الإفاقة (PLS)", darija: "وضعية الأمان (PLS)" },
    refroidissement_eau: { fr: "Refroidissement à l'eau", en: "Water cooling", ar: "التبريد بالماء", darija: "التبريد بالماء" },
    vetements_retires: { fr: "Zone protégée sans produit", en: "Area protected", ar: "حماية المنطقة المحروقة", darija: "البلاصة محمية" },
    position_repos: { fr: "Position de repos", en: "Resting position", ar: "وضعية الراحة", darija: "وضعية الراحة" },
    secours_en_route: { fr: "Secours en route / arrivés", en: "Responders on the way", ar: "الإسعاف في الطريق", darija: "الإسعاف فالطريق" },
  };

  const SUMMARY_HEADERS = {
    fr: { title: "BILAN SECOURISTE (141 / 15)", scenario: "Situation", priority: "Priorité", location: "Localisation", landmark: "Repère", started: "Début", call_time: "Appel lancé", rcp_time: "RCP démarrée", previous: "Scénarios précédents", none: "Aucune information collectée pour le moment." },
    en: { title: "FIRST-AID SUMMARY (141 / 15)", scenario: "Situation", priority: "Priority", location: "Location", landmark: "Landmark", started: "Started", call_time: "Call made", rcp_time: "CPR started", previous: "Previous scenarios", none: "No information collected yet." },
    ar: { title: "ملخص الإسعاف (141 / 15)", scenario: "الحالة", priority: "الأولوية", location: "الموقع", landmark: "علامة مميزة", started: "البداية", call_time: "وقت الاتصال", rcp_time: "بداية الإنعاش", previous: "الحالات السابقة", none: "لم تُجمع أي معلومات بعد." },
    darija: { title: "ملخص الإسعاف (141 / 15)", scenario: "الحالة", priority: "الأولوية", location: "البلاصة", landmark: "علامة قريبة", started: "وقت البداية", call_time: "وقت الاتصال", rcp_time: "بداية الضغط على الصدر", previous: "الحالات اللي دازو", none: "مازال ما تجمعو حتى معلومات." },
  };

  const EVENT_LABELS = {
    started_at: { fr: "Session démarrée", en: "Session started", ar: "بدء الجلسة", darija: "بدات الجلسة" },
    scenario_started_at: { fr: "Protocole activé", en: "Protocol started", ar: "تفعيل البروتوكول", darija: "بدا البروتوكول" },
    call_started_at: { fr: "Appel 141 / 15 lancé", en: "141 / 15 call placed", ar: "الاتصال بـ 141 / 15", darija: "عيّطنا لـ 141 / 15" },
    rcp_started_at: { fr: "Compressions RCP démarrées", en: "CPR compressions started", ar: "بدء الضغطات الصدرية", darija: "بدا الضغط على الصدر" },
    cooling_started_at: { fr: "Refroidissement à l'eau démarré", en: "Water cooling started", ar: "بدء التبريد بالماء", darija: "بدا التبريد بالماء" },
    pls_started_at: { fr: "Mise en PLS effectuée", en: "Placed in recovery position", ar: "وضع المصاب في PLS", darija: "تحط فوضعية الأمان (PLS)" },
  };

  const MONITORING_TIPS = {
    arret_cardiaque: {
      fr: ["Poursuivez les compressions sans interruption jusqu'à l'arrivée du SAMU.", "Suivez les instructions vocales du DAE s'il est disponible."],
      en: ["Continue chest compressions without interruption until EMS arrives.", "Follow AED voice prompts if available."],
      ar: ["استمر في الضغطات الصدرية دون توقف حتى وصول الإسعاف.", "اتبع تعليمات جهاز إزالة الرجفان إن وجد."],
      darija: ["كمّل الضغط على الصدر بلا ما تحبس حتى يوصل الإسعاف.", "تبع هضرة جهاز DAE إلا كان موجود."],
    },
    hemorragie_externe: {
      fr: ["Maintenez la pression continue sur la plaie sans retirer le linge.", "Couvrez la victime pour éviter qu'elle ne se refroidisse."],
      en: ["Keep continuous pressure on the wound without removing the cloth.", "Keep the person warm while waiting."],
      ar: ["حافظ على الضغط المستمر دون إزالة القماش.", "حافظ على دفء المصاب أثناء الانتظار."],
      darija: ["بقى ضاغط على الجرحة بلا ما تحيد الثوب.", "غطي الشخص باش ما يبردش."],
    },
    etouffement_obstruction: {
      fr: ["Surveillez la respiration et la reprise d'une toux normale.", "Consultez un médecin (141/15) même si l'objet est sorti."],
      en: ["Monitor breathing and normal coughing.", "Seek medical assessment (141/15) even if the object came out."],
      ar: ["راقب التنفس والسعال الطبيعي.", "استشر طبيباً (141/15) حتى بعد خروج الجسم العالق."],
      darija: ["بقى مراقب التنفس ديالو.", "سول الطبيب (141/15) واخا خرجات ديك الحاجة."],
    },
    inconscience_pls: {
      fr: ["Vérifiez la respiration toutes les minutes.", "Ne donnez rien à boire ni à manger."],
      en: ["Check breathing every minute.", "Do not give food or drink."],
      ar: ["تحقق من التنفس كل دقيقة.", "لا تعطه أي طعام أو شراب."],
      darija: ["راقب التنفس كل دقيقة.", "ما تعطيه لا ما ياكل لا ما يشرب."],
    },
    brulure_grave: {
      fr: ["Poursuivez le refroidissement à l'eau tempérée (15 min au total).", "Ne percez aucune cloque et n'appliquez aucun corps gras."],
      en: ["Continue lukewarm water cooling (15 min total).", "Do not pop blisters or apply creams."],
      ar: ["واصل التبريد بالماء الفاتر لمدة 15 دقيقة.", "لا تثقب الفقاعات ولا تضع أي كريمات."],
      darija: ["كمّل التبريد بالماء دافي لمدة 15 دقيقة.", "ما تثقبش النبالات وما تدهن بوالو."],
    },
    malaise_douleur_thoracique: {
      fr: ["Gardez la personne au repos strict sans aucun effort.", "Ne donnez rien à boire ni à manger sans avis du 141."],
      en: ["Keep the person at strict rest with no effort.", "Give no food or drink without 141 medical advice."],
      ar: ["أبقِ الشخص في راحة تامة دون أي مجهود.", "لا تعطه طعاماً أو شراباً دون إذن 141."],
      darija: ["خلي الشخص مرتاح بلا حتى مجهود.", "ما تعطيه لا ماكل لا شراب بلا إذن 141."],
    },
  };

  const EVENT_FIELD_MAP = {
    appel_lance: "call_started_at",
    rcp_demarree: "rcp_started_at",
    refroidissement_eau: "cooling_started_at",
    pls_realisee: "pls_started_at",
  };

  const ARABIC_RE = /[\u0600-\u06FF]/;
  const ARABIC_TOKEN_RE = /[\u0600-\u06FF]+/g;
  const LATIN_TOKEN_RE = /[a-z0-9]+/g;
  const ARABIC_DIACRITICS_RE = /[\u064B-\u065F\u0670\u0640]/g;
  const ARABIZI_RE = /\b(?:[a-z]+[3579][a-z0-9]*|[3579][a-z]+)\b/;
  const DARIJA_AR_MARKERS = [
    "شنو", "واش", "بزاف", "راه", "ماشي", "ديال", "فاش", "حريق", "سخفة", "حصلت", "كيتنفس",
    "كيتخنق", "كتخنق", "كنخنق", "كنختنق", "ندير", "كاين", "راجل", "عفاك", "عافاك",
    "ضارني", "ضارو", "كيضرني", "كيضرو", "دارني", "طاح", "سخفان", "حوايج", "بومبية",
  ];
  const DARIJA_LATIN_MARKERS = [
    "kayn", "makaynch", "bezaf", "bzaf", "t7re9", "7sel", "7el9", "9alb", "kitnefes",
    "ma b9ach", "machi", "w9a3", "3lash", "3awed", "3endo", "7ri9", "sedro", "sedri",
    "tay7", "ta7", "dem", "iyeh", "walo", "kmmel", "drtha", "ma fhemtch", "wach",
    "chno", "shno", "khouya", "khti", "sakhfan", "skhef", "ghma", "3afak", "daba",
    "is3af", "tbib", "kaysil", "may9derch", "7er9a", "dyal", "dial", "rah", "raha",
    "chwiya", "safi", "ndir", "ndiro", "rajl", "rajel", "khn9", "khne9", "khnq",
    "ikhtina9", "khtinaq", "makhno9", "darni", "daro", "kayderni", "kaydero",
  ];
  const EN_MARKERS = [
    "bleeding", "choking", "burn", "burned", "chest pain", "cardiac", "unconscious",
    "breathing", "help", "repeat", "next", "why did", "actually", "wrong",
    "suffocating", "suffocate", "pain", "chest", "fainted", "heart", "blood",
  ];

  const AR_PREFIXES = [
    "وال", "بال", "كال", "فال", "ولل", "لل", "ال",
    "كاي", "كي", "كا", "كن", "كت", "غادي", "غا", "يت", "تن", "نت",
    "ما", "و", "ف", "ب", "ل", "ك", "ت", "ي", "ن", "م",
  ];
  const AR_SUFFIXES = ["كما", "هما", "ني", "نا", "كم", "هم", "هن", "ها", "ات", "ين", "ون", "ان", "ه", "و", "ي", "ت", "ش"];
  const LATIN_STOPWORDS = new Set([
    "le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "a", "au", "aux", "en", "et", "ou",
    "il", "elle", "ils", "elles", "je", "tu", "nous", "vous", "on", "me", "te", "se", "est", "sont",
    "que", "qui", "quoi", "ce", "ca", "c", "mon", "ma", "mes", "ton", "sa", "son", "ses", "dans",
    "sur", "avec", "pour", "par", "tres", "trop", "beaucoup", "the", "an", "is", "are", "was", "my",
    "his", "her", "in", "on", "to", "for", "of", "with", "what", "should", "do", "help", "ai", "j",
    "suis", "pas", "plus", "ne", "n", "kayn", "kayna", "shno", "chno", "wach", "ndir", "ndiro",
    "rajl", "rajel", "mra", "weld", "bent", "wa7ed", "chi", "haja", "3afak", "daba", "b", "f", "w",
  ]);
  const AR_STOPWORDS = new Set([
    "في", "من", "الي", "علي", "عن", "مع", "هو", "هي", "هم", "انا", "انت", "نحن", "هذا", "هذه",
    "كاين", "كاينه", "واحد", "راجل", "مرا", "شنو", "واش", "ندير", "نديرو", "عفاك", "عافاك", "دابا",
    "بزاف", "شويه", "غير", "فيه", "فيها", "ليه", "ليها", "ديال", "لي", "اللي", "راه", "راها", "يا",
  ]);
  const NEGATION_LATIN = new Set(["ne", "pas", "plus", "sans", "no", "not", "never", "stopped", "ma", "makaynch", "machi", "walo", "bila", "bla"]);
  const NEGATION_AR = new Set(["ما", "لا", "بدون", "بلا", "ليس", "مش", "ماشي", "توقف", "وقف"]);

  const ARABIZI_DIGRAPHS = [["kh", "خ"], ["gh", "غ"], ["sh", "ش"], ["ch", "ش"], ["th", "ث"], ["dh", "ذ"], ["ph", "ف"], ["ou", "و"]];
  const ARABIZI_MAP = {
    3: "ع", 7: "ح", 9: "ق", 5: "خ", 2: "ا", 8: "غ",
    q: "ق", k: "ك", g: "ج", j: "ج", d: "د", t: "ت",
    r: "ر", z: "ز", s: "س", f: "ف", l: "ل", m: "م",
    n: "ن", h: "ه", w: "و", b: "ب", p: "ب", v: "ف",
    y: "ي", c: "س", x: "كس",
  };
  const ARABIZI_HINTS = [
    "sedr", "sadr", "9alb", "qalb", "galb", "nzif", "nazif", "majrou", "jarh", "darni", "daro",
    "khn9", "khnq", "khne", "khna", "khtina", "mkhn", "makhn", "7el9", "7sel", "wa7l", "wa7el",
    "t7re", "7er9", "7or9", "m7ro", "3afya", "skhf", "sakhf", "ghma", "fa9d", "wa3y", "ta7",
    "jawb", "tnfs", "tnefs", "kaysil", "w9ef", "wqef", "7ri9", "dam", "dem", "wja3", "alam",
  ];

  const SCENARIO_AR_ROOTS = {
    arret_cardiaque: ["قلب", "نبض", "توقف", "وقف", "نفس"],
    hemorragie_externe: ["نزف", "دم", "جرح", "سيل", "قطع"],
    etouffement_obstruction: ["خنق", "وحل", "حصل", "حلق", "شرق", "غص", "بلع", "سد"],
    inconscience_pls: ["وعي", "فقد", "غمي", "غم", "سخف", "جوب", "طاح", "طيح", "استجب"],
    brulure_grave: ["حرق", "عافي", "نار", "سخن", "طيب", "حمض", "ضو", "كهرب", "غلي"],
    malaise_douleur_thoracique: ["صدر", "وجع", "ضر", "الم", "ضيق", "جلط", "ذبح", "سخف", "وعك", "ضغط"],
  };
  const SCENARIO_LATIN_STEMS = {
    arret_cardiaque: ["cardiac", "arrest", "arret", "coeur", "heart", "pulse", "pouls", "respir", "breath", "reanim", "rcp", "cpr"],
    hemorragie_externe: ["saign", "hemorrag", "hemorrhag", "sang", "blood", "bleed", "plaie", "wound", "coupur", "cut"],
    etouffement_obstruction: ["etouf", "obstru", "chok", "suffoc", "strangl", "fausse route", "gorge", "throat", "aval", "swallow"],
    inconscience_pls: ["inconscien", "unconscious", "evanou", "faint", "passed out", "pls", "connaissanc", "repond", "respond", "unrespons", "coma", "collaps"],
    brulure_grave: ["brul", "burn", "scald", "incend", "acide", "acid", "chimiqu", "chemical", "electroc", "eau chaude", "bouillant", "hot water"],
    malaise_douleur_thoracique: ["poitrin", "chest", "thorac", "thorax", "oppress", "infarct", "malaise", "crise cardia", "heart attack", "tightness"],
  };

  function foldEmphatics(s) {
    return String(s || "")
      .replace(/ص/g, "س")
      .replace(/ض/g, "د")
      .replace(/ط/g, "ت")
      .replace(/ظ/g, "ذ")
      .replace(/[أإآ]/g, "ا")
      .replace(/ة/g, "ه")
      .replace(/ى/g, "ي");
  }

  function stripArabicRoots(token) {
    const cands = new Set([token]);
    const queue = [token];
    while (queue.length) {
      const cur = queue.pop();
      if (cur.length <= 2) continue;
      for (const p of AR_PREFIXES) {
        if (cur.startsWith(p) && cur.length - p.length >= 2) {
          const nxt = cur.slice(p.length);
          if (!cands.has(nxt)) {
            cands.add(nxt);
            if (cands.size < 28) queue.push(nxt);
          }
        }
      }
      for (const s of AR_SUFFIXES) {
        if (cur.endsWith(s) && cur.length - s.length >= 2) {
          const nxt = cur.slice(0, -s.length);
          if (!cands.has(nxt)) {
            cands.add(nxt);
            if (cands.size < 28) queue.push(nxt);
          }
        }
      }
      if (cur.length >= 4 && cur[0] === "ا" && cur[2] === "ت") {
        const nxt = cur[1] + cur.slice(3);
        if (!cands.has(nxt)) {
          cands.add(nxt);
          if (cands.size < 28) queue.push(nxt);
        }
      }
      if ((cur.length === 4 || cur.length === 5) && cur[1] === "ت") {
        const nxt = cur[0] + cur.slice(2);
        if (!cands.has(nxt)) {
          cands.add(nxt);
          if (cands.size < 28) queue.push(nxt);
        }
      }
      const noLong = cur.replace(/[اوي]/g, "");
      if (noLong.length >= 2 && !cands.has(noLong)) {
        cands.add(noLong);
      }
    }
    return cands;
  }

  function looksLikeArabizi(tok) {
    return /[3579]/.test(tok) || ARABIZI_HINTS.some((h) => tok.includes(h));
  }

  function arabiziToSkeleton(token) {
    let s = String(token || "").toLowerCase();
    for (const [dig, ar] of ARABIZI_DIGRAPHS) s = s.split(dig).join(ar);
    let out = "";
    for (const ch of s) {
      if (ch >= "\u0600" && ch <= "\u06FF") out += ch;
      else if (ARABIZI_MAP[ch]) out += ARABIZI_MAP[ch];
    }
    return out;
  }

  const CHANGE_SCENARIO_MARKERS = [
    "changer de scenario", "changer de scénario", "pas une ", "pas un ", "ce n'est pas",
    "je me suis trompe", "je me suis trompé", "autre probleme", "autre problème",
    "en fait non", "wrong scenario", "actually ", "not a burn", "not bleeding",
    "ماشي ", "غلطت", "machi ", "la machi",
  ];
  const OFF_PROTOCOL_MARKERS = [
    "pourquoi", "quelle est la cause", "c'est grave", "c est grave", "diagnostic",
    "why ", "what caused", "is it serious", "لماذا", "شنو السبب", "علاش", "3lash", "chno ssbab",
  ];
  const REPEAT_MARKERS = ["repeter", "répéter", "repete", "répète", "repeat", "again", "pas compris", "عاود", "3awed", "ma fhemtch"];
  const NEXT_MARKERS = ["suivant", "next", "continue", "التالي", "زيد", "kmmel"];
  const YES_MARKERS = ["oui", "yes", "ok", "d'accord", "fait", "c'est fait", "نعم", "أيوه", "اه", "iyeh", "ah", "drtha", "eh"];
  const NO_MARKERS = ["non", "no", "pas encore", "لا", "لالا", "walo", "ma kaynch"];

  function norm(text) {
    return String(text || "").trim().toLowerCase().replace(/\s+/g, " ");
  }

  function normalizeForNlp(text) {
    let raw = norm(text);
    if (!raw) return "";
    raw = raw.replace(/œ/g, "oe").replace(/æ/g, "ae");
    if (typeof raw.normalize === "function") {
      raw = raw.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    }
    raw = raw.replace(ARABIC_DIACRITICS_RE, "");
    raw = raw.replace(/[أإآٱ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي");
    raw = raw.replace(/(.)\1{2,}/g, "$1$1");
    return raw.replace(/\s+/g, " ").trim();
  }

  function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function containsWordOrPhrase(text, marker) {
    if (marker.includes(" ") || ARABIC_RE.test(marker) || /\d/.test(marker)) {
      return text.includes(marker);
    }
    return new RegExp(`\\b${escapeRegex(marker)}\\b`).test(text);
  }

  function normalizeDisplayLang(lang) {
    if (lang === "darija_latin") return "darija";
    if (lang === "fr" || lang === "en" || lang === "ar" || lang === "darija") return lang;
    return "fr";
  }

  function detectLanguage(text) {
    const raw = String(text || "");
    const low = norm(raw);
    if (ARABIC_RE.test(raw)) {
      return DARIJA_AR_MARKERS.some((m) => raw.includes(m)) ? "darija" : "ar";
    }
    if (
      DARIJA_LATIN_MARKERS.some((m) => containsWordOrPhrase(low, m)) ||
      ARABIZI_RE.test(low) ||
      /\b(?:ma\s+)?(?:kay|kan|kat|kit(?!ch))[a-z]{3,}\b/.test(low)
    ) {
      return "darija_latin";
    }
    if (EN_MARKERS.some((m) => containsWordOrPhrase(low, m))) {
      return "en";
    }
    return "fr";
  }

  function classifyScenario(text) {
    const nlpText = normalizeForNlp(text);
    const detectedLanguage = detectLanguage(text);
    if (!nlpText) return { scenario_id: "inconnu", detected_language: detectedLanguage };

    const allAr = nlpText.match(ARABIC_TOKEN_RE) || [];
    const allLat = nlpText.match(LATIN_TOKEN_RE) || [];
    const arTokens = allAr.filter((t) => !AR_STOPWORDS.has(t));
    const latTokens = allLat.filter((t) => !LATIN_STOPWORDS.has(t));
    const isDarijaCtx = detectedLanguage === "darija_latin";

    const arStems = new Set();
    for (const tok of arTokens) {
      for (const st of stripArabicRoots(tok)) arStems.add(st);
    }
    const arabiziStems = new Set();
    for (const tok of latTokens) {
      if (isDarijaCtx || looksLikeArabizi(tok)) {
        const skel = arabiziToSkeleton(tok);
        if (skel) {
          arabiziStems.add(skel);
          for (const st of stripArabicRoots(skel)) arabiziStems.add(st);
        }
      }
    }
    const unified = new Set([...arStems, ...arabiziStems]);
    const foldedArabizi = new Set([...arabiziStems].map(foldEmphatics));

    const hasNeg =
      allLat.some((t) => NEGATION_LATIN.has(t)) ||
      allAr.some((t) => NEGATION_AR.has(t)) ||
      /\bma\s*(?:kay|ki|ka|b9a)/.test(nlpText) ||
      /ما\s*(?:ك|ب|ي|ت)|لا\s*(?:ي|ت)|بدون|بلا/.test(nlpText);

    const hasChest = unified.has("صدر") || foldedArabizi.has(foldEmphatics("صدر")) || ["poitrin", "chest", "thorac", "thorax"].some((s) => nlpText.includes(s));
    const hasPain = ["وجع", "ضر", "الم", "ضار", "حرق", "ضغط", "ضيق"].some((r) => unified.has(r)) || ["douleur", "mal ", "pain", "oppress", "tight", "7ri9", "darni", "daro"].some((s) => nlpText.includes(s));
    const hasHeart = unified.has("قلب") || ["coeur", "heart", "cardiac", "cardia"].some((s) => nlpText.includes(s));
    const hasBreathing = unified.has("نفس") || ["respir", "breath", "tnfs", "tnefs"].some((s) => nlpText.includes(s));
    const hasStop = unified.has("وقف") || unified.has("توقف") || ["arret", "arrest", "stop"].some((s) => nlpText.includes(s));
    const hasChokeRoot = unified.has("خنق") || [...arabiziStems].some((sk) => sk.includes("خنق"));
    const isDarijaPain = (nlpText.includes("حريق") || nlpText.includes("7ri9")) && !["ماء", "سخن", "ساخن", "طايب", "عافي", "نار", "حمض", "ضو", "lma", "tayb", "3afya"].some((w) => nlpText.includes(w));

    const scores = {};
    for (const sid of Object.keys(SCENARIO_AR_ROOTS)) scores[sid] = 0;

    for (const [sid, roots] of Object.entries(SCENARIO_AR_ROOTS)) {
      for (const root of roots) {
        const fRoot = foldEmphatics(root);
        let matched = unified.has(root) || foldedArabizi.has(fRoot);
        if (!matched && root.length === 3) {
          matched = [...foldedArabizi].some((sk) => sk.length <= 7 && sk.includes(fRoot));
        }
        if (!matched) continue;

        if (sid === "arret_cardiaque") {
          if (root === "نفس") { if (hasNeg && !hasChokeRoot) scores[sid] += 3; continue; }
          if (root === "وقف" || root === "توقف") { if (hasHeart || unified.has("نبض")) scores[sid] += 3.5; continue; }
          if (root === "قلب") {
            if (hasStop) scores[sid] += 3.5;
            else if (hasPain) scores.malaise_douleur_thoracique += 2.5;
            continue;
          }
          scores[sid] += 3;
        } else if (sid === "brulure_grave") {
          if (root === "حرق" && (isDarijaPain || hasChest)) continue;
          if (root === "ضو" && !unified.has("حرق")) continue;
          if (root === "سخن" && !["ماء", "حرق", "غلي"].some((w) => unified.has(w))) continue;
          if (root === "طيب" && !unified.has("حرق") && !nlpText.includes("ماء")) continue;
          scores[sid] += 3;
        } else if (sid === "malaise_douleur_thoracique") {
          if (root === "صدر") scores[sid] += 3.5;
          else if (root === "وجع" || root === "ضر" || root === "ضار" || root === "الم") { if (hasChest || hasHeart) scores[sid] += 2.5; continue; }
          else if (root === "ضغط" || root === "ضيق") { if (hasChest || hasBreathing || hasHeart) scores[sid] += 2; continue; }
          else if (root === "سخف") { scores[sid] += 1.2; continue; }
          else scores[sid] += 2.5;
        } else if (sid === "inconscience_pls") {
          if (root === "جوب") { if (hasNeg) scores[sid] += 3; continue; }
          if (root === "طاح" || root === "طيح") { if (hasNeg || unified.has("وعي") || unified.has("غمي")) scores[sid] += 2.5; continue; }
          if (root === "فقد") { if (unified.has("وعي")) scores[sid] += 3; continue; }
          if (root === "غم" && !unified.has("غمي") && ![...arabiziStems].some((sk) => sk.startsWith("غم") && sk.length <= 3)) continue;
          scores[sid] += 2.8;
        } else if (sid === "etouffement_obstruction") {
          if (root === "حصل") {
            if (unified.has("حلق") || unified.has("بلع") || ["حصلت", "حصلات", "حصل ليه", "حصل ليها", "7sel"].some((w) => nlpText.includes(w))) scores[sid] += 3;
            continue;
          }
          if (root === "سد") { if (hasBreathing || unified.has("حلق")) scores[sid] += 2.5; continue; }
          if (root === "بلع") { if (unified.has("حلق") || hasBreathing) scores[sid] += 2; continue; }
          scores[sid] += 3.2;
        } else if (sid === "hemorragie_externe") {
          if (root === "قطع" && !unified.has("دم") && !unified.has("نزف")) continue;
          if (root === "سيل" && !unified.has("دم") && !nlpText.includes("kaysil")) continue;
          if (root === "دم" && !allAr.some((t) => /^(?:و|ب|ل|ال)?دم$/.test(t)) && !allLat.some((t) => t === "dem" || t === "dam")) continue;
          scores[sid] += 3;
        }
      }
    }

    for (const [sid, stems] of Object.entries(SCENARIO_LATIN_STEMS)) {
      for (const stem of stems) {
        const matched = stem.includes(" ") ? nlpText.includes(stem) : latTokens.some((t) => t.startsWith(stem));
        if (!matched) continue;
        if (sid === "arret_cardiaque") {
          if (stem === "respir" || stem === "breath") { if (hasNeg && !hasChokeRoot) scores[sid] += 3; continue; }
          if (stem === "coeur" || stem === "heart") { if (hasStop) scores[sid] += 3.2; continue; }
          if (stem === "arret") { if (hasHeart || nlpText.includes("cardia")) scores[sid] += 3.2; continue; }
        }
        if (sid === "inconscience_pls" && (stem === "repond" || stem === "respond") && !hasNeg) continue;
        if (sid === "hemorragie_externe" && stem === "cut" && (isDarijaCtx || (!nlpText.includes("blood") && !nlpText.includes("bleed")))) continue;
        if (sid === "etouffement_obstruction" && (stem === "aval" || stem === "swallow") && !["travers", "wrong", "objet", "object"].some((w) => nlpText.includes(w))) continue;
        scores[sid] += 2.6;
      }
    }

    if ((hasChest || hasHeart) && hasPain) scores.malaise_douleur_thoracique += 2.5;
    if (hasHeart && hasStop) scores.arret_cardiaque += 2.5;
    if (hasBreathing && hasNeg && !hasChokeRoot) scores.arret_cardiaque += 2;
    if (hasChokeRoot) scores.etouffement_obstruction += 1.5;

    let bestScenario = "inconnu";
    let bestScore = 0;
    for (const [sid, sc] of Object.entries(scores)) {
      if (sc > bestScore) {
        bestScore = sc;
        bestScenario = sid;
      }
    }

    return { scenario_id: bestScenario, detected_language: detectedLanguage };
  }

  function classifyReply(text) {
    const low = norm(text);
    const detectedLanguage = detectLanguage(text);

    if (CHANGE_SCENARIO_MARKERS.some((m) => low.includes(m))) return { reply_kind: "changer_scenario", detected_language: detectedLanguage };
    if (OFF_PROTOCOL_MARKERS.some((m) => low.includes(m))) return { reply_kind: "question_hors_protocole", detected_language: detectedLanguage };
    if (REPEAT_MARKERS.some((m) => containsWordOrPhrase(low, m))) return { reply_kind: "repeter", detected_language: detectedLanguage };
    if (NEXT_MARKERS.some((m) => containsWordOrPhrase(low, m))) return { reply_kind: "suivant", detected_language: detectedLanguage };
    if (YES_MARKERS.some((m) => containsWordOrPhrase(low, m))) return { reply_kind: "oui", detected_language: detectedLanguage };
    if (NO_MARKERS.some((m) => containsWordOrPhrase(low, m))) return { reply_kind: "non", detected_language: detectedLanguage };
    if (low === "la" || (detectedLanguage === "darija_latin" && containsWordOrPhrase(low, "la"))) {
      return { reply_kind: "non", detected_language: detectedLanguage };
    }
    return { reply_kind: "autre", detected_language: detectedLanguage };
  }

  function nowIso() {
    return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  }

  function formatHHMM(isoTs) {
    if (!isoTs) return null;
    const d = new Date(isoTs);
    if (Number.isNaN(d.getTime())) return isoTs;
    const hh = String(d.getUTCHours()).padStart(2, "0");
    const mm = String(d.getUTCMinutes()).padStart(2, "0");
    return `${hh}:${mm} UTC`;
  }

  function ensureStartedEvent(bilan) {
    const next = Object.assign({}, bilan || {});
    const events = Object.assign({}, next.events || {});
    const now = nowIso();
    if (!events.started_at) events.started_at = now;
    events.updated_at = now;
    next.events = events;
    return next;
  }

  function getProtocol(scenarioId) {
    return PROTOCOLS.find((p) => p.scenario_id === scenarioId) || null;
  }

  function getStep(scenarioId, stepOrder) {
    const proto = getProtocol(scenarioId);
    if (!proto) return null;
    return proto.steps.find((s) => Number(s.step_order) === Number(stepOrder)) || null;
  }

  function searchOfficialDocs(query, scenarioId, lang) {
    const low = norm(query);
    let bestDoc = null;
    let bestScore = -1;

    for (const doc of OFFICIAL_DOCS) {
      let score = 0;
      if (scenarioId && doc.scenario_id === scenarioId) score += 3;
      for (const kw of doc.keywords || []) {
        if (low.includes(kw)) score += 2;
      }
      if (score > bestScore) {
        bestScore = score;
        bestDoc = doc;
      }
    }

    if (!bestDoc || bestScore <= 0) return null;
    const content = bestDoc.content || {};
    return {
      text: content[lang] || content.fr || "",
      source: bestDoc.source || "Documentation officielle",
    };
  }

  function buildBilanSummary(state) {
    const lang = normalizeDisplayLang(state.language);
    const h = SUMMARY_HEADERS[lang] || SUMMARY_HEADERS.fr;
    const bilan = state.bilan || {};
    const gps = state.gps || {};
    const events = bilan.events || {};
    const lines = [h.title];

    const scenarioId = state.scenario_id || bilan.scenario_id;
    const proto = getProtocol(scenarioId);
    let scenarioTitle = state.scenario_title;
    if (!scenarioTitle && proto) {
      scenarioTitle = proto.title[lang] || proto.title.fr || scenarioId;
    }

    if (scenarioTitle) lines.push(`- ${h.scenario}: ${scenarioTitle}`);
    if (proto && proto.priorite) lines.push(`- ${h.priority}: ${proto.priorite}`);

    if (gps.latitude !== null && gps.latitude !== undefined && gps.longitude !== null && gps.longitude !== undefined) {
      const acc = gps.accuracy_m !== null && gps.accuracy_m !== undefined ? ` (±${gps.accuracy_m}m)` : "";
      lines.push(`- ${h.location}: ${gps.latitude}, ${gps.longitude}${acc}`);
    }
    if (gps.landmark) lines.push(`- ${h.landmark}: ${gps.landmark}`);

    if (events.started_at) lines.push(`- ${h.started}: ${formatHHMM(events.started_at)}`);
    if (events.call_started_at) lines.push(`- ${h.call_time}: ${formatHHMM(events.call_started_at)}`);
    if (events.rcp_started_at) lines.push(`- ${h.rcp_time}: ${formatHHMM(events.rcp_started_at)}`);

    const ignored = new Set(["scenario_id", "previous_scenarios", "events"]);
    const collected = [];
    for (const [k, v] of Object.entries(bilan)) {
      if (ignored.has(k) || v === null || v === undefined || v === "") continue;
      const labelPack = FIELD_LABELS[k] || {};
      const label = labelPack[lang] || labelPack.fr || k;
      collected.push(`- ${label}: ${v}`);
    }

    const prev = Array.isArray(bilan.previous_scenarios) ? bilan.previous_scenarios : [];
    if (prev.length) {
      const prevStr = prev
        .filter((p) => p && typeof p === "object")
        .map((p) => (lang === "en" ? `${p.scenario_id} (step ${p.stopped_at_step})` : `${p.scenario_id} (étape ${p.stopped_at_step})`))
        .join(", ");
      if (prevStr) collected.push(`- ${h.previous}: ${prevStr}`);
    }

    if (collected.length) lines.push(...collected);
    else if (!scenarioTitle) lines.push(h.none);

    return lines.join("\n");
  }

  function buildCompletionDetails(state) {
    const lang = normalizeDisplayLang(state.language);
    const bilan = state.bilan || {};
    const events = bilan.events || {};
    const timeline = [];
    const order = ["started_at", "scenario_started_at", "call_started_at", "rcp_started_at", "cooling_started_at", "pls_started_at"];

    for (const key of order) {
      if (events[key]) {
        const pack = EVENT_LABELS[key] || {};
        timeline.push({ time: formatHHMM(events[key]) || events[key], label: pack[lang] || pack.fr || key });
      }
    }

    const scenarioId = state.scenario_id || bilan.scenario_id;
    const tipsPack = MONITORING_TIPS[scenarioId] || {};
    return {
      timeline,
      monitoring_tips: tipsPack[lang] || tipsPack.fr || [],
    };
  }

  function loadStoredState() {
    try {
      const raw = localStorage.getItem(LOCAL_STATE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function saveStoredState(state) {
    try {
      localStorage.setItem(LOCAL_STATE_KEY, JSON.stringify(state));
    } catch (_) {}
  }

  function clearStoredState() {
    try {
      localStorage.removeItem(LOCAL_STATE_KEY);
    } catch (_) {}
  }

  function generateId() {
    if (global.crypto && typeof global.crypto.randomUUID === "function") {
      return global.crypto.randomUUID();
    }
    return `local-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
  }

  function makeBaseState(sessionId, language, gps) {
    return {
      session_id: sessionId || generateId(),
      language: normalizeDisplayLang(language || "fr"),
      gps: Object.assign({ latitude: null, longitude: null, accuracy_m: null, landmark: null }, gps || {}),
      scenario_id: null,
      scenario_title: null,
      current_step: 1,
      current_bilan_field: null,
      current_transitions: {},
      guardrail_notice: null,
      bilan: ensureStartedEvent({}),
      bilan_summary: "",
      instruction_short: "",
      check_question: "",
      is_completed: false,
      emergency: EMERGENCY_DEFAULT,
      fallback_used: true,
      offline_server_down: true,
    };
  }

  function applyStepPayload(state, lang) {
    const scenarioId = state.scenario_id;
    if (!scenarioId || state.is_completed) return state;

    const proto = getProtocol(scenarioId);
    const step = getStep(scenarioId, state.current_step || 1);
    if (!proto || !step) {
      state.is_completed = true;
      state.current_transitions = {};
      state.instruction_short = UI_MESSAGES.protocol_done[lang];
      state.check_question = UI_MESSAGES.ask_responders[lang];
      return state;
    }

    state.scenario_title = proto.title[lang] || proto.title.fr || scenarioId;
    state.current_bilan_field = step.bilan_field;
    state.current_transitions = step.transitions || {};
    state.instruction_short = step.instruction_short[lang] || step.instruction_short.fr || "";
    state.check_question = step.check_question[lang] || step.check_question.fr || "";
    state.is_completed = false;
    return state;
  }

  function handleExplicitLanguageChange(message, currentLang) {
    const low = norm(message);
    const triggers = ["parle en", "continue en", "switch to", "change language", "هضر ب", "تكلم ب", "كمل ب"];
    if (!triggers.some((t) => low.includes(t))) return currentLang;

    const map = {
      arabe: "ar", arabic: "ar", "بالعربية": "ar", "العربية": "ar",
      darija: "darija", "بالدارجة": "darija", "الدارجة": "darija",
      anglais: "en", english: "en", "انجليزية": "en",
      "français": "fr", francais: "fr", french: "fr", "فرنسية": "fr",
    };
    for (const [kw, code] of Object.entries(map)) {
      if (low.includes(kw)) return code;
    }
    return currentLang;
  }

  function classifyAndAssignScenario(state, message) {
    const cls = classifyScenario(message);
    const lang = normalizeDisplayLang(state.language || cls.detected_language);
    state.language = lang;

    if (cls.scenario_id === "inconnu") {
      const docHit = searchOfficialDocs(message, null, lang);
      if (docHit && docHit.text) {
        state.scenario_id = null;
        state.scenario_title = null;
        state.current_step = 1;
        state.current_bilan_field = null;
        state.instruction_short = `${docHit.text} (${docHit.source})`;
        state.check_question = UI_MESSAGES.ask_scenario[lang];
        state.guardrail_notice = null;
        state.is_completed = false;
        return state;
      }

      const ambig = ["tete", "tête", "vertige", "tomb", "tombe", "malaise", "respire", "conscien", "headache", "dizzy", "fell", "collapsed", "rassi", "doukha", "ta7", "sakhfan", "صداع", "دوخة", "سقط", "أغمي", "يتنفس"];
      const isAmbiguous = ambig.some((m) => norm(message).includes(m));
      state.scenario_id = null;
      state.scenario_title = null;
      state.current_step = 1;
      state.current_bilan_field = null;
      state.instruction_short = isAmbiguous ? UI_MESSAGES.triage_clarify[lang] : UI_MESSAGES.triage_no_info[lang];
      state.check_question = UI_MESSAGES.ask_scenario[lang];
      state.guardrail_notice = null;
      state.is_completed = false;
      return state;
    }

    state.bilan = ensureStartedEvent(state.bilan);
    state.bilan.scenario_id = cls.scenario_id;
    state.bilan.events.scenario_started_at = nowIso();
    state.scenario_id = cls.scenario_id;
    state.current_step = 1;
    state.current_transitions = {};
    state.guardrail_notice = null;
    state.is_completed = false;
    return applyStepPayload(state, lang);
  }

  function processTurn(options) {
    const { sessionId, message, language, gps } = options || {};
    const existing = loadStoredState();
    let state = existing && (!sessionId || existing.session_id === sessionId)
      ? Object.assign({}, existing)
      : makeBaseState(sessionId, language, gps);

    if (sessionId) state.session_id = sessionId;
    if (language && (language !== "fr" || !state.scenario_id)) {
      state.language = normalizeDisplayLang(language);
    }
    state.language = handleExplicitLanguageChange(message, state.language);
    if (gps && (gps.latitude !== null || gps.longitude !== null || gps.landmark)) {
      state.gps = Object.assign({}, state.gps, gps);
    }

    state.bilan = ensureStartedEvent(state.bilan);
    state.fallback_used = true;
    state.offline_server_down = true;
    state.emergency = state.emergency || EMERGENCY_DEFAULT;

    const lang = normalizeDisplayLang(state.language);

    if (!state.scenario_id) {
      classifyAndAssignScenario(state, message);
    } else {
      const reply = classifyReply(message);
      const currentStep = Number(state.current_step || 1);
      const stepObj = getStep(state.scenario_id, currentStep);
      const bilanField = state.current_bilan_field || (stepObj && stepObj.bilan_field) || `step_${currentStep}_reply`;

      if (reply.reply_kind === "changer_scenario") {
        const prev = Array.isArray(state.bilan.previous_scenarios) ? state.bilan.previous_scenarios.slice() : [];
        prev.push({ scenario_id: state.scenario_id, stopped_at_step: currentStep });
        state.bilan.previous_scenarios = prev;
        delete state.bilan.scenario_id;
        state.scenario_id = null;
        state.scenario_title = null;
        state.current_step = 1;
        state.current_bilan_field = null;
        state.current_transitions = {};
        state.is_completed = false;
        classifyAndAssignScenario(state, message);
      } else if (reply.reply_kind === "question_hors_protocole") {
        const docHit = searchOfficialDocs(message, state.scenario_id, lang);
        state.guardrail_notice = docHit && docHit.text
          ? `${docHit.text} (${docHit.source})`
          : UI_MESSAGES.no_diagnosis_notice[lang];
        if (!state.instruction_short) applyStepPayload(state, lang);
      } else if (reply.reply_kind === "repeter") {
        state.guardrail_notice = null;
        if (!state.instruction_short) applyStepPayload(state, lang);
      } else if (state.is_completed) {
        const val = reply.reply_kind === "oui" || reply.reply_kind === "non" ? reply.reply_kind : message;
        state.bilan.secours_en_route = val;
        state.guardrail_notice = null;
        state.instruction_short = UI_MESSAGES.protocol_done[lang];
        state.check_question = UI_MESSAGES.ask_responders[lang];
      } else {
        const val = reply.reply_kind === "oui" || reply.reply_kind === "non" ? reply.reply_kind : message;
        state.bilan[bilanField] = val;
        const evKey = EVENT_FIELD_MAP[bilanField];
        if (evKey && val === "oui" && !state.bilan.events[evKey]) {
          state.bilan.events[evKey] = nowIso();
        }

        const transitions = (stepObj && stepObj.transitions) || state.current_transitions || {};
        const rule = reply.reply_kind === "oui" ? transitions.on_yes : reply.reply_kind === "non" ? transitions.on_no : null;

        if (rule && typeof rule === "object") {
          const noticeKey = rule.notice_key;
          if (rule.complete) {
            state.current_transitions = {};
            state.instruction_short = (UI_MESSAGES[noticeKey] || UI_MESSAGES.protocol_done)[lang];
            state.check_question = UI_MESSAGES.ask_responders[lang];
            state.guardrail_notice = null;
            state.is_completed = true;
          } else if (rule.switch_scenario) {
            const prev = Array.isArray(state.bilan.previous_scenarios) ? state.bilan.previous_scenarios.slice() : [];
            prev.push({
              scenario_id: state.scenario_id,
              stopped_at_step: currentStep,
              reason: `transition:${bilanField}=${reply.reply_kind}`,
            });
            state.bilan.previous_scenarios = prev;
            state.bilan.scenario_id = rule.switch_scenario;
            state.bilan.events.scenario_started_at = nowIso();
            state.scenario_id = rule.switch_scenario;
            state.scenario_title = null;
            state.current_step = Number(rule.step || 1);
            state.current_transitions = {};
            state.guardrail_notice = noticeKey && UI_MESSAGES[noticeKey] ? UI_MESSAGES[noticeKey][lang] : null;
            state.is_completed = false;
            applyStepPayload(state, lang);
          }
        } else {
          state.current_step = currentStep + 1;
          state.guardrail_notice = null;
          applyStepPayload(state, lang);
        }
      }
    }

    state.bilan_summary = buildBilanSummary(state);
    state.completion_details = state.is_completed ? buildCompletionDetails(state) : null;
    saveStoredState(state);
    return state;
  }

  function syncFromServerState(data, gps) {
    if (!data || typeof data !== "object") return;
    const prev = loadStoredState();
    const merged = {
      session_id: data.session_id || (prev && prev.session_id) || generateId(),
      language: normalizeDisplayLang(data.language || (prev && prev.language) || "fr"),
      gps: Object.assign({}, (prev && prev.gps) || {}, data.gps || {}, gps || {}),
      scenario_id: data.scenario_id || null,
      scenario_title: data.scenario_title || null,
      current_step: Number(data.current_step || 1),
      current_bilan_field: data.current_bilan_field || (getStep(data.scenario_id, data.current_step || 1) || {}).bilan_field || null,
      current_transitions: data.current_transitions || (getStep(data.scenario_id, data.current_step || 1) || {}).transitions || {},
      guardrail_notice: data.guardrail_notice || null,
      bilan: data.bilan ? ensureStartedEvent(data.bilan) : ensureStartedEvent({}),
      bilan_summary: data.bilan_summary || "",
      instruction_short: data.instruction_short || "",
      check_question: data.check_question || "",
      is_completed: Boolean(data.is_completed),
      emergency: data.emergency || EMERGENCY_DEFAULT,
      completion_details: data.completion_details || null,
      fallback_used: Boolean(data.fallback_used),
      offline_server_down: false,
    };
    saveStoredState(merged);
  }

  global.SecoursLocalFallback = {
    processTurn,
    syncFromServerState,
    loadStoredState,
    clearStoredState,
  };
})(window);
