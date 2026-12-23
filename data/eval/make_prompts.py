"""Generates judge_prompts.jsonl (60 prompts: 20 QA, 20 summarization, 20 translation;
30 Urdu-prompted, 30 English-prompted). Edit the lists below, then rerun:
    python data/eval/make_prompts.py
Urdu text should be proof-read by a native speaker before final evaluation.
"""
import json
from pathlib import Path

QA_UR = [
    ("پاکستان کا دارالحکومت کون سا شہر ہے؟", "اسلام آباد"),
    ("قائداعظم محمد علی جناح کب اور کہاں پیدا ہوئے؟", "25 دسمبر 1876، کراچی"),
    ("علامہ اقبال کو شاعرِ مشرق کیوں کہا جاتا ہے؟", ""),
    ("پانی کس درجہ حرارت پر ابلتا ہے؟", "سطح سمندر پر 100 درجے سینٹی گریڈ"),
    ("دریائے سندھ کہاں سے نکلتا ہے اور کہاں گرتا ہے؟", "تبت سے نکل کر بحیرۂ عرب میں گرتا ہے"),
    ("صحت مند رہنے کے لیے تین اچھی عادات بتائیں۔", ""),
    ("کمپیوٹر میں سی پی یو کا کیا کام ہے؟", ""),
    ("مینارِ پاکستان کس شہر میں واقع ہے اور یہ کس واقعے کی یاد میں بنایا گیا؟", "لاہور، قراردادِ پاکستان 1940"),
    ("فوٹو سنتھیسس کیا ہے؟ آسان الفاظ میں سمجھائیں۔", ""),
    ("اگر ایک قلم کی قیمت 25 روپے ہو تو 8 قلم کتنے روپے کے ہوں گے؟", "200 روپے"),
]
QA_EN = [
    ("What is the capital of Pakistan?", "Islamabad"),
    ("Who wrote the national anthem of Pakistan?", "Hafeez Jalandhari"),
    ("Why is the sky blue? Answer in two or three sentences.", ""),
    ("What is the difference between weather and climate?", ""),
    ("Name the highest mountain in Pakistan and its height.", "K2, 8,611 m"),
    ("Give three tips for preparing for a university exam.", ""),
    ("What does a large language model do, in simple terms?", ""),
    ("If a train travels 120 km in 2 hours, what is its average speed?", "60 km/h"),
    ("What is the main function of the human heart?", ""),
    ("Explain what recycling is and why it matters.", ""),
]

SUM_UR_PASSAGES = [
    "پاکستان میں پانی کی کمی ایک سنگین مسئلہ بنتی جا رہی ہے۔ آبادی میں تیزی سے اضافہ، ڈیموں کی کمی اور پانی کا غیر ضروری استعمال اس کی بڑی وجوہات ہیں۔ ماہرین کا کہنا ہے کہ اگر فوری اقدامات نہ کیے گئے تو آنے والے برسوں میں صورتحال مزید خراب ہو سکتی ہے۔ حکومت اور عوام دونوں کو پانی کی بچت کے لیے مل کر کام کرنا ہوگا۔",
    "لاہور کو پاکستان کا ثقافتی دل کہا جاتا ہے۔ یہاں بادشاہی مسجد، شاہی قلعہ اور شالامار باغ جیسی تاریخی عمارتیں موجود ہیں۔ لاہور اپنے لذیذ کھانوں اور زندہ دل لوگوں کی وجہ سے بھی مشہور ہے۔ ہر سال لاکھوں سیاح اس شہر کی سیر کے لیے آتے ہیں۔",
    "موبائل فون نے ہماری زندگی کو آسان بنا دیا ہے۔ اب ہم دنیا کے کسی بھی کونے میں بیٹھے شخص سے فوراً بات کر سکتے ہیں۔ تاہم موبائل فون کا حد سے زیادہ استعمال نیند کی کمی، آنکھوں کی کمزوری اور توجہ میں کمی کا باعث بنتا ہے۔ اس لیے اس کا متوازن استعمال ضروری ہے۔",
    "کرکٹ پاکستان کا سب سے مقبول کھیل ہے۔ پاکستان نے 1992 میں عمران خان کی قیادت میں کرکٹ ورلڈ کپ جیتا۔ اس کے بعد 2009 میں ٹی ٹوئنٹی ورلڈ کپ اور 2017 میں چیمپئنز ٹرافی بھی جیتی۔ ملک کے ہر گلی محلے میں نوجوان کرکٹ کھیلتے نظر آتے ہیں۔",
    "تعلیم کسی بھی قوم کی ترقی کی بنیاد ہے۔ تعلیم یافتہ افراد بہتر روزگار حاصل کرتے ہیں اور معاشرے میں مثبت کردار ادا کرتے ہیں۔ پاکستان میں اب بھی لاکھوں بچے اسکول نہیں جاتے، جس کی بڑی وجہ غربت ہے۔ اس مسئلے کے حل کے لیے مفت اور معیاری تعلیم کی فراہمی ضروری ہے۔",
    "موسمیاتی تبدیلی کی وجہ سے دنیا بھر میں درجہ حرارت بڑھ رہا ہے۔ پاکستان ان ممالک میں شامل ہے جو اس سے سب سے زیادہ متاثر ہو رہے ہیں۔ 2022 کے سیلاب نے ملک کے بڑے حصے کو نقصان پہنچایا اور لاکھوں لوگ بے گھر ہو گئے۔ درخت لگانا اور صاف توانائی کا استعمال اس مسئلے سے نمٹنے میں مدد دے سکتا ہے۔",
    "رمضان المبارک اسلامی کیلنڈر کا نواں مہینہ ہے۔ اس مہینے میں مسلمان صبح سے شام تک روزہ رکھتے ہیں۔ روزہ صبر، ہمدردی اور ضبطِ نفس سکھاتا ہے۔ رمضان کے اختتام پر عید الفطر منائی جاتی ہے۔",
    "مصنوعی ذہانت ایک ایسی ٹیکنالوجی ہے جو کمپیوٹر کو انسانوں کی طرح سوچنے اور سیکھنے کے قابل بناتی ہے۔ آج کل یہ طب، تعلیم اور کاروبار سمیت کئی شعبوں میں استعمال ہو رہی ہے۔ تاہم ماہرین خبردار کرتے ہیں کہ اس کے غلط استعمال سے نوکریوں اور ذاتی معلومات کو خطرہ ہو سکتا ہے۔",
    "گندم پاکستان کی اہم ترین فصل ہے اور زیادہ تر پنجاب میں کاشت کی جاتی ہے۔ یہ ملک کی خوراک کی بنیادی ضرورت پوری کرتی ہے۔ اس سال کم بارشوں کی وجہ سے گندم کی پیداوار میں کمی کا خدشہ ہے۔ کسانوں نے حکومت سے سستی کھاد اور پانی کی فراہمی کا مطالبہ کیا ہے۔",
    "کتب بینی ایک بہترین مشغلہ ہے۔ کتابیں پڑھنے سے انسان کی معلومات میں اضافہ ہوتا ہے اور سوچنے کی صلاحیت بہتر ہوتی ہے۔ بدقسمتی سے انٹرنیٹ اور سوشل میڈیا کی وجہ سے نوجوانوں میں کتابیں پڑھنے کا رجحان کم ہو رہا ہے۔ اسکولوں میں لائبریریوں کو فعال بنا کر اس رجحان کو بدلا جا سکتا ہے۔",
]
SUM_EN_PASSAGES = [
    "Solar energy is becoming one of the cheapest sources of electricity in the world. In Pakistan, many households have installed rooftop solar panels to cope with rising electricity bills and frequent power cuts. Experts say the government should improve net-metering policies so that more people can sell extra electricity back to the grid. However, the high upfront cost is still a barrier for low-income families.",
    "The Indus Valley Civilization was one of the world's earliest urban cultures, flourishing around 2500 BCE. Its major cities, such as Mohenjo-daro and Harappa, had planned streets, drainage systems and granaries. The people traded with Mesopotamia and used a script that has still not been deciphered. The civilization declined around 1900 BCE, possibly due to climate change and shifts in river courses.",
    "Regular physical activity has many benefits for both body and mind. Doctors recommend at least 150 minutes of moderate exercise per week for adults. Exercise lowers the risk of heart disease, diabetes and depression. Even simple activities like brisk walking or climbing stairs can make a difference.",
    "A new study found that students who sleep at least eight hours before an exam perform better than those who stay up late studying. Researchers tested 200 university students over one semester. Those who slept well scored on average 10 percent higher. The authors suggest that sleep helps the brain consolidate memories.",
    "Plastic pollution is a growing threat to oceans. Millions of tonnes of plastic enter the sea every year, harming fish, birds and turtles. Microplastics have even been found in drinking water and human blood. Many countries are now banning single-use plastic bags and encouraging reusable alternatives.",
    "The city council announced a plan to plant 100,000 trees over the next three years. The project aims to reduce air pollution and lower summer temperatures. Volunteers and schools will be invited to take part in planting drives. Critics say the city must also make sure the trees are watered and protected after planting.",
    "Remote work became common during the COVID-19 pandemic. Many employees enjoy saving time on commuting and having a flexible schedule. On the other hand, some workers report feeling isolated and find it hard to separate work from home life. Companies are now experimenting with hybrid models that combine office and home work.",
    "Honeybees play a vital role in agriculture by pollinating crops such as apples, almonds and sunflowers. In recent years, bee populations have declined because of pesticides, disease and habitat loss. Scientists warn that fewer bees could lead to lower crop yields and higher food prices. Farmers are being encouraged to plant wildflowers and reduce pesticide use.",
    "The local library has launched free coding classes for teenagers every Saturday. The classes teach the basics of Python and web development. Organizers hope the program will help young people find jobs in the technology sector. So far, more than 80 students have signed up, and there is a waiting list.",
    "Electric cars are gaining popularity because they produce no tailpipe emissions and are cheaper to run than petrol cars. However, they are still expensive to buy, and charging stations are limited in many countries. Battery technology is improving quickly, increasing the driving range of new models. Governments are offering tax incentives to speed up adoption.",
]

TR_EN2UR = [
    "Knowledge is the key to success.",
    "Please close the door when you leave the room.",
    "The weather is very pleasant today.",
    "My brother is studying computer science at university.",
    "Drinking enough water every day is good for your health.",
    "The meeting has been postponed until next Monday.",
    "Pakistan is famous for its beautiful mountains and rivers.",
    "Could you tell me the way to the nearest hospital?",
    "Children should be encouraged to read books.",
    "Hard work never goes to waste.",
]
TR_UR2EN = [
    "میں روزانہ صبح سات بجے اٹھتا ہوں۔",
    "یہ کتاب بہت دلچسپ ہے، آپ بھی ضرور پڑھیں۔",
    "کل شام بارش کی وجہ سے سڑکیں بند تھیں۔",
    "ہمیں اپنے ماحول کو صاف رکھنا چاہیے۔",
    "میری امی بہت مزیدار بریانی بناتی ہیں۔",
    "امتحان کی تیاری کے لیے وقت کی پابندی ضروری ہے۔",
    "اسلام آباد ایک خوبصورت اور پرسکون شہر ہے۔",
    "کیا آپ مجھے بتا سکتے ہیں کہ ٹرین کب روانہ ہوگی؟",
    "سچ بولنا ایک اچھی عادت ہے۔",
    "انٹرنیٹ نے دنیا کو ایک گلوبل ولیج بنا دیا ہے۔",
]


def main():
    rows = []
    for i, (q, ref) in enumerate(QA_UR, 1):
        rows.append({"id": f"qa_ur_{i:02d}", "task": "qa", "lang": "ur", "expected_lang": "ur", "prompt": q, "reference": ref})
    for i, (q, ref) in enumerate(QA_EN, 1):
        rows.append({"id": f"qa_en_{i:02d}", "task": "qa", "lang": "en", "expected_lang": "en", "prompt": q, "reference": ref})
    for i, p in enumerate(SUM_UR_PASSAGES, 1):
        rows.append({"id": f"sum_ur_{i:02d}", "task": "summarization", "lang": "ur", "expected_lang": "ur",
                     "prompt": f"درج ذیل متن کا ایک یا دو جملوں میں خلاصہ لکھیں:\n\n{p}", "reference": ""})
    for i, p in enumerate(SUM_EN_PASSAGES, 1):
        rows.append({"id": f"sum_en_{i:02d}", "task": "summarization", "lang": "en", "expected_lang": "en",
                     "prompt": f"Summarize the following text in one or two sentences:\n\n{p}", "reference": ""})
    for i, s in enumerate(TR_EN2UR, 1):
        rows.append({"id": f"tr_en2ur_{i:02d}", "task": "translation", "lang": "en", "expected_lang": "ur",
                     "prompt": f"Translate the following sentence into Urdu:\n\n{s}", "reference": ""})
    for i, s in enumerate(TR_UR2EN, 1):
        rows.append({"id": f"tr_ur2en_{i:02d}", "task": "translation", "lang": "ur", "expected_lang": "en",
                     "prompt": f"درج ذیل جملے کا انگریزی میں ترجمہ کریں:\n\n{s}", "reference": ""})
    out = Path(__file__).with_name("judge_prompts.jsonl")
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} prompts -> {out}")


if __name__ == "__main__":
    main()
