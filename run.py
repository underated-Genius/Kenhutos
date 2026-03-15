#!/usr/bin/env python3
"""
KenHut OS — Application Launcher

Usage:
    python3 run.py               # Start the server
    python3 run.py --seed        # Initialise DB + seed data, then start
    python3 run.py --seed-only   # Seed only, don't start server
    python3 run.py --reset       # Drop + recreate DB, re-seed, start
    python3 run.py --host 0.0.0.0 --port 8080   # Custom host/port
"""
import sys
import os
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def banner():
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║            KenHut OS  v1.0                          ║")
    print("║   Church & School Management System                 ║")
    print("║   Kenhut SDA Church  ·  Kenhut School              ║")
    print("║   Kasarani, Nairobi, Kenya                         ║")
    print("╚══════════════════════════════════════════════════════╝")


def run_seed():
    """Seed the database with initial data."""
    from app.database import init_db, get_db
    import random
    from datetime import date, timedelta
    from app.utils.auth import hash_password
    from app.utils.helpers import (generate_member_number, generate_donation_receipt,
                                    generate_fee_receipt, generate_admission_number,
                                    generate_employee_number)

    print("\n🌱  Initialising database…")
    os.makedirs("database", exist_ok=True)
    init_db()
    db = get_db()

    # ── helpers ──────────────────────────────────────────────────
    SURNAMES = ["Kamau","Njoroge","Mwangi","Ochieng","Otieno","Wanjiku","Kimani",
                "Gitau","Kariuki","Njenga","Mutua","Kiprotich","Chebet","Korir",
                "Auma","Adhiambo","Wambui","Ndungu","Muthoni","Muriithi","Kinyua",
                "Macharia","Ngugi","Waweru","Karanja","Ndirangu","Maina","Irungu"]
    NAMES_M = ["David","Samuel","Peter","John","James","Michael","Joseph","Daniel",
               "Moses","Emmanuel","Elijah","Paul","Stephen","Philip","Timothy",
               "Benjamin","Joshua","Caleb","Andrew","Thomas","Mark","Aaron"]
    NAMES_F = ["Mary","Grace","Faith","Hope","Joy","Ruth","Esther","Sarah",
               "Rachel","Lydia","Naomi","Hannah","Deborah","Elizabeth","Agnes",
               "Dorothy","Eunice","Priscilla","Miriam","Leah","Rebecca","Abigail"]
    AREAS = ["Kasarani","Roysambu","Mwiki","Githurai","Zimmerman","Kahawa","Ruiru"]
    OCCUPATIONS = ["Teacher","Nurse","Engineer","Accountant","Business Person",
                   "Farmer","Driver","Police Officer","Civil Servant","Doctor"]

    def rdate(sy=1960, ey=2000):
        s, e = date(sy,1,1), date(ey,12,31)
        return s + timedelta(days=random.randint(0,(e-s).days))

    def rphone():
        return random.choice(["0700","0711","0722","0733","0740","0750","0757",
                               "0768","0772","0790","0110"]) + \
               "".join(str(random.randint(0,9)) for _ in range(6))

    # ── Users ─────────────────────────────────────────────────────
    users_data = [
        ("admin","System Administrator","admin@kenhut.church","ADMIN","Admin@2025"),
        ("pastor.david","Pastor David Kamau","pastor@kenhut.church","CHURCH_STAFF","Church@2025"),
        ("elder.peter","Elder Peter Gitau","elder@kenhut.church","CHURCH_STAFF","Church@2025"),
        ("head.sarah","Sarah Mwangi","headteacher@kenhut.school","SCHOOL_HEAD","School@2025"),
        ("teacher.grace","Grace Njoroge","grace.n@kenhut.school","TEACHER","Teacher@2025"),
        ("teacher.john","John Otieno","john.o@kenhut.school","TEACHER","Teacher@2025"),
        ("teacher.esther","Esther Chebet","esther.c@kenhut.school","TEACHER","Teacher@2025"),
        ("teacher.samuel","Samuel Kariuki","samuel.k@kenhut.school","TEACHER","Teacher@2025"),
        ("parent.james","James Kariuki",None,"PARENT","Parent@2025"),
    ]
    for uname,fname,email,role,pwd in users_data:
        if not db.execute("SELECT id FROM users WHERE username=?",(uname,)).fetchone():
            db.execute("INSERT INTO users (username,full_name,email,role,password_hash) VALUES (?,?,?,?,?)",
                       (uname,fname,email,role,hash_password(pwd)))
    db.commit()
    print(f"   ✓ {len(users_data)} users")

    # ── Departments ───────────────────────────────────────────────
    depts = [
        ("Sabbath School","SS","📖","Bible study & spiritual nurturing","Every Sabbath 9:00 AM","Sanctuary"),
        ("Personal Ministries","PM","🙏","Evangelism and outreach","Second Sabbath monthly","Church Hall"),
        ("Youth Ministry (AY)","AY","🌟","Adventist Youth ministry","Every Sabbath 3:00 PM","Youth Hall"),
        ("Pathfinders","PF","⛺","Pathfinder Club for ages 10–15","Every Saturday 3:00 PM","School Grounds"),
        ("Adventurers","ADV","🎒","Adventurer Club for ages 4–9","Every Saturday 2:00 PM","School Hall"),
        ("Women's Ministries","WM","👩","Ministry to and through women","First Sabbath monthly","Fellowship Hall"),
        ("Men's Ministries","MM","👨","Ministry to and through men","Third Sabbath monthly","Board Room"),
        ("Children's Ministries","CM","🧒","Ministry for children under 10","Every Sabbath 9:00 AM","Cradle Roll"),
        ("Health Ministries","HM","🏥","Community health programs","Monthly","Hall"),
        ("Music Ministry","MUS","🎵","Choir and worship music","Every Friday 6:00 PM","Sanctuary"),
        ("Communication","COM","📡","Media, bulletin and communications","Monthly","Board Room"),
        ("Stewardship","STW","💰","Financial stewardship education","Quarterly","Board Room"),
        ("Education Department","EDU","🎓","School liaison and education advocacy","Monthly","School"),
        ("Deacons","DCN","🤝","Service and care ministry","Monthly","Fellowship Hall"),
        ("Deaconesses","DCE","💐","Women care and hospitality","Monthly","Fellowship Hall"),
    ]
    for n,c,icon,desc,sched,venue in depts:
        if not db.execute("SELECT id FROM departments WHERE name=?",(n,)).fetchone():
            db.execute("INSERT INTO departments (name,code,icon,description,meeting_schedule,meeting_venue) VALUES (?,?,?,?,?,?)",
                       (n,c,icon,desc,sched,venue))
    db.commit()
    print(f"   ✓ {len(depts)} departments")

    # ── Members ───────────────────────────────────────────────────
    dept_ids = [r['id'] for r in db.execute("SELECT id FROM departments").fetchall()]
    existing = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    added = 0
    for i in range(65 - existing):
        g = random.choice(["Male","Female"])
        fn = random.choice(NAMES_M if g=="Male" else NAMES_F)
        ln = random.choice(SURNAMES)
        dob = rdate(1950,2000)
        bap_y = min(dob.year+random.randint(12,35), 2024)
        bap = date(bap_y, random.randint(1,12), random.randint(1,28))
        status = random.choices(["Active","Inactive","Transferred In"], weights=[82,10,8])[0]
        db.execute("""INSERT INTO members (member_number,first_name,last_name,gender,
            date_of_birth,marital_status,phone,address,occupation,
            baptism_date,baptism_church,membership_date,membership_status,
            spiritual_gifts,next_of_kin,next_of_kin_phone,next_of_kin_relation)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (f"KH-{(existing+i+1):05d}",fn,ln,g,dob.isoformat(),
             random.choice(["Single","Married","Widowed"]),
             rphone(),f"{random.choice(AREAS)}, Nairobi",random.choice(OCCUPATIONS),
             bap.isoformat(),"Kenhut SDA Church",bap.isoformat(),status,
             "Teaching, Prayer",f"Mary {ln}",rphone(),"Spouse"))
        db.commit()
        mid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        for did in random.sample(dept_ids, min(2,len(dept_ids))):
            db.execute("INSERT INTO department_memberships (member_id,department_id,role,joined_date) VALUES (?,?,?,?)",
                       (mid,did,random.choice(["Member","Member","Director","Secretary"]),bap.isoformat()))
        db.commit()
        added += 1
    print(f"   ✓ {added} members added (total: {db.execute('SELECT COUNT(*) FROM members').fetchone()[0]})")

    # ── Events ────────────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0:
        admin_id = db.execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]
        events = [
            ("Sabbath Morning Worship","Sabbath Service","Regular weekly worship","2025-03-01T09:00","2025-03-01T12:00","Kenhut SDA Church","Pastor David Kamau","Walking in Faith","Hebrews 11:1","Completed",187),
            ("Week of Prayer","Evangelistic Campaign","Annual prayer week","2025-03-10T18:30","2025-03-17T20:00","Kenhut SDA Church","Elder Samuel Mwangi","Renewal","Joel 2:12","Completed",210),
            ("Church Board Meeting Q1","Church Board Meeting","Quarterly review","2025-03-15T14:00",None,"Board Room",None,"","","Completed",22),
            ("Evangelistic Campaign — Kasarani","Evangelistic Campaign","Community outreach series","2025-04-20T18:00","2025-05-03T20:30","Kasarani Open Ground","Evang. John Ochieng","Hope for Tomorrow","Isaiah 40:31","Upcoming",None),
            ("Baptism Service","Baptism Service","New believers baptism","2025-05-03T10:00",None,"Kenhut SDA Church","Pastor David Kamau","Born Again","Romans 6:4","Upcoming",None),
            ("Pathfinder Investiture","Pathfinder Activity","Annual investiture","2025-06-07T09:00",None,"School Grounds",None,"","","Upcoming",None),
            ("Health Seminar — Lifestyle Diseases","Seminar","Free community health seminar","2025-04-12T09:00",None,"School Hall",None,"","","Upcoming",None),
            ("Youth Rally","Youth Rally","AY Day programme","2025-05-24T09:00",None,"School Grounds",None,"Youth for Christ","1 Tim 4:12","Upcoming",None),
        ]
        for t,et,d,sd,ed,v,p,th,sc,st,att in events:
            db.execute("INSERT INTO events (title,event_type,description,start_date,end_date,venue,preacher,theme,scripture,status,actual_attendance,created_by_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (t,et,d,sd,ed,v,p,th,sc,st,att,admin_id))
        db.commit()
        print(f"   ✓ {len(events)} events")

    # ── Donations ─────────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM donations").fetchone()[0] < 50:
        mids = [r[0] for r in db.execute("SELECT id FROM members WHERE membership_status='Active'").fetchall()]
        ctr = db.execute("SELECT COUNT(*) FROM donations").fetchone()[0] + 1
        cnt = 0
        for month in range(1,4):
            for mid in random.sample(mids, min(40,len(mids))):
                for dtype,prob,amin,amax in [
                    ("Tithe",0.70,1000,6000),
                    ("Combined Budget Offering",0.85,100,500),
                    ("Local Church Budget",0.55,100,400),
                    ("Sabbath School Offering",0.65,50,250),
                    ("Building Fund",0.12,500,5000),
                    ("Evangelism",0.08,500,2000),
                ]:
                    if random.random() < prob:
                        am = random.choice(range(amin,amax+1,100 if amin>=500 else 50))
                        method = random.choice(["Cash","Cash","M-Pesa"])
                        ref = "QGK"+"".join(str(random.randint(0,9)) for _ in range(7)) if method=="M-Pesa" else None
                        db.execute("INSERT INTO donations (receipt_number,member_id,donation_type,amount,payment_method,reference_number,donation_date,recorded_by_id) VALUES (?,?,?,?,?,?,?,1)",
                                   (f"RCP-2025{month:02d}-{ctr:04d}",mid,dtype,float(am),method,ref,f"2025-{month:02d}-{random.randint(1,28):02d}"))
                        ctr += 1; cnt += 1
            db.commit()
        print(f"   ✓ {cnt} donations")

    # ── Learning Areas ────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM learning_areas").fetchone()[0] == 0:
        las = [
            ("Literacy Activities","LIT","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("Mathematical Activities","MAT","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("Kiswahili Language Activities","KIS","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("Environmental Activities","ENV","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("Religious Education Activities","CRE","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("Movement and Creative Activities","MCA","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("Hygiene and Nutrition Activities","HYG","PP1,PP2,Grade 1,Grade 2,Grade 3"),
            ("English","ENG","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Mathematics","MTH","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Kiswahili","KSW","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Integrated Science","ISC","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Social Studies","SST","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Religious Education","REL","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Creative Arts","CRA","Grade 4,Grade 5,Grade 6"),
            ("Physical and Health Education","PHE","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Home Science","HMS","Grade 4,Grade 5,Grade 6"),
            ("Agriculture","AGR","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("ICT","ICT","Grade 4,Grade 5,Grade 6,JSS 1,JSS 2,JSS 3"),
            ("Pre-Technical Studies","PTS","JSS 1,JSS 2,JSS 3"),
            ("Business Studies","BST","JSS 1,JSS 2,JSS 3"),
            ("Life Skills Education","LSE","JSS 1,JSS 2,JSS 3"),
            ("Creative Arts and Sports","CAS","JSS 1,JSS 2,JSS 3"),
        ]
        for n,c,g in las:
            db.execute("INSERT INTO learning_areas (name,code,grade_levels) VALUES (?,?,?)",(n,c,g))
        db.commit()
        print(f"   ✓ {len(las)} CBC learning areas")

    # ── Academic Terms ────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM academic_terms").fetchone()[0] == 0:
        for ay,tn,name,sd,ed,curr in [
            (2025,1,"Term 1 2025","2025-01-08","2025-04-04",1),
            (2025,2,"Term 2 2025","2025-05-05","2025-07-25",0),
            (2025,3,"Term 3 2025","2025-09-01","2025-11-14",0),
            (2024,3,"Term 3 2024","2024-09-02","2024-11-15",0),
        ]:
            db.execute("INSERT INTO academic_terms (academic_year,term_number,name,start_date,end_date,is_current) VALUES (?,?,?,?,?,?)",
                       (ay,tn,name,sd,ed,curr))
        db.commit()

    # ── Teachers ─────────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM teachers").fetchone()[0] == 0:
        for emp,fn,ln,ph,tsc,qual,spec,hd in [
            ("EMP/2020/001","Grace","Njoroge","0722111001","TSC789456","B.Ed (Primary)","English & Kiswahili","2020-01-06"),
            ("EMP/2021/002","John","Otieno","0733222002","TSC654321","B.Ed (Science)","Mathematics & Science","2021-05-03"),
            ("EMP/2019/003","Esther","Chebet","0700333003","TSC111222","Dip. Education","Pre-Primary CBC","2019-01-07"),
            ("EMP/2022/004","Samuel","Kariuki","0711444004","TSC333444","B.Ed (Arts)","Social Studies & CRE","2022-09-05"),
            ("EMP/2023/005","Miriam","Wanjiku","0722555005","TSC555666","B.Ed (Primary)","Lower Primary CBC","2023-01-09"),
        ]:
            db.execute("INSERT INTO teachers (employee_number,first_name,last_name,phone,tsc_number,qualification,specialization,hire_date) VALUES (?,?,?,?,?,?,?,?)",
                       (emp,fn,ln,ph,tsc,qual,spec,hd))
        db.commit()
        print("   ✓ 5 teachers")

    # ── Classrooms ────────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM classrooms").fetchone()[0] == 0:
        t_ids = [r[0] for r in db.execute("SELECT id FROM teachers ORDER BY id").fetchall()]
        for name,grade,ctid,room,cap in [
            ("PP1","PP1",t_ids[2] if len(t_ids)>2 else None,"Room 1",30),
            ("PP2","PP2",t_ids[4] if len(t_ids)>4 else None,"Room 2",30),
            ("Grade 1","Grade 1",t_ids[0] if t_ids else None,"Room 3",35),
            ("Grade 2","Grade 2",t_ids[4] if len(t_ids)>4 else None,"Room 4",35),
            ("Grade 3","Grade 3",t_ids[0] if t_ids else None,"Room 5",35),
            ("Grade 4","Grade 4",t_ids[1] if len(t_ids)>1 else None,"Room 6",40),
            ("Grade 5","Grade 5",t_ids[3] if len(t_ids)>3 else None,"Room 7",40),
            ("Grade 6","Grade 6",t_ids[1] if len(t_ids)>1 else None,"Room 8",40),
            ("JSS 1","JSS 1",t_ids[3] if len(t_ids)>3 else None,"Room 9",45),
        ]:
            db.execute("INSERT INTO classrooms (name,grade_level,academic_year,class_teacher_id,room_number,capacity) VALUES (?,?,2025,?,?,?)",
                       (name,grade,ctid,room,cap))
        db.commit()
        print("   ✓ 9 classrooms")

    # ── Students ─────────────────────────────────────────────────
    SM = ["Brian","Kevin","Allan","Dennis","Victor","Eric","Ian","Felix","Ronald","George"]
    SF = ["Sharon","Cynthia","Mercy","Hilda","Caroline","Vivian","Lynette","Belinda","Purity","Winnie"]
    DOB_MAP = {"PP1":(2020,2021),"PP2":(2019,2020),"Grade 1":(2018,2019),"Grade 2":(2017,2018),
               "Grade 3":(2016,2017),"Grade 4":(2015,2016),"Grade 5":(2014,2015),
               "Grade 6":(2013,2014),"JSS 1":(2012,2013)}
    cls_list = db.execute("SELECT id, grade_level FROM classrooms").fetchall()
    ex_s = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    s_added = 0
    for i in range(85 - ex_s):
        g = random.choice(["Male","Female"])
        fn = random.choice(SM if g=="Male" else SF)
        ln = random.choice(SURNAMES)
        cls = random.choice(cls_list)
        dob_r = DOB_MAP.get(cls['grade_level'],(2010,2018))
        dob = rdate(dob_r[0],dob_r[1])
        adm = f"KHS/2025/{(ex_s+i+1):04d}"
        db.execute("INSERT INTO students (admission_number,first_name,last_name,date_of_birth,gender,admission_date,current_grade,guardian_name,guardian_phone,guardian_relation,is_church_member) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (adm,fn,ln,dob.isoformat(),g,"2025-01-08",cls['grade_level'],f"{random.choice(NAMES_M)} {ln}",rphone(),random.choice(["Father","Mother","Guardian"]),1 if random.random()<0.35 else 0))
        db.commit()
        sid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.execute("INSERT INTO class_enrollments (student_id,classroom_id,academic_year,term,enrollment_date) VALUES (?,?,2025,1,'2025-01-08')",(sid,cls['id']))
        db.commit()
        s_added += 1
    if s_added:
        print(f"   ✓ {s_added} students (total: {db.execute('SELECT COUNT(*) FROM students').fetchone()[0]})")

    # ── Fee Payments ──────────────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0] == 0:
        FEE_MAP = {
            "PP1":{"Tuition":8000,"Lunch":4500,"Activity Fee":1500},
            "PP2":{"Tuition":8000,"Lunch":4500,"Activity Fee":1500},
            "Grade 1":{"Tuition":9000,"Lunch":4500,"Activity Fee":1500},
            "Grade 2":{"Tuition":9000,"Lunch":4500,"Activity Fee":1500},
            "Grade 3":{"Tuition":9000,"Lunch":4500,"Activity Fee":1500},
            "Grade 4":{"Tuition":10000,"Lunch":5000,"Activity Fee":2000},
            "Grade 5":{"Tuition":10000,"Lunch":5000,"Activity Fee":2000},
            "Grade 6":{"Tuition":10000,"Lunch":5000,"Activity Fee":2000},
            "JSS 1":{"Tuition":15000,"Lunch":5000,"Activity Fee":3000,"Books & Stationery":3500},
        }
        students = db.execute("SELECT id, current_grade FROM students WHERE is_active=1").fetchall()
        rctr = 1; fp_cnt = 0
        for s in students:
            for ftype,due in FEE_MAP.get(s['current_grade'],{"Tuition":9000}).items():
                pt = random.choices(["full","partial","unpaid"],weights=[60,25,15])[0]
                paid = due if pt=="full" else (random.choice([int(due*0.25),int(due*0.5),int(due*0.75)]) if pt=="partial" else 0)
                bal = max(0,due-paid)
                status = "Paid" if bal==0 else ("Partial" if paid>0 else "Unpaid")
                method = random.choice(["Cash","M-Pesa","Bank Transfer"])
                ref = "QGK"+"".join(str(random.randint(0,9)) for _ in range(7)) if method=="M-Pesa" else None
                db.execute("INSERT INTO fee_payments (receipt_number,student_id,academic_year,term,fee_type,amount_due,amount_paid,balance,payment_date,payment_method,reference_number,status,recorded_by_id) VALUES (?,?,2025,1,?,?,?,?,?,?,?,?,1)",
                           (f"SCH-202501-{rctr:04d}",s['id'],ftype,float(due),float(paid),float(bal),f"2025-01-{random.randint(8,31):02d}",method,ref,status))
                rctr += 1; fp_cnt += 1
        db.commit()
        print(f"   ✓ {fp_cnt} fee payment records")

    db.close()
    print("\n   ✅ Database ready!")
    print("   Default login: admin / Admin@2025\n")


def main():
    banner()
    parser = argparse.ArgumentParser(description="KenHut OS Launcher")
    parser.add_argument("--seed", action="store_true", help="Seed database before starting")
    parser.add_argument("--seed-only", action="store_true", help="Seed only, don't start server")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate database")
    parser.add_argument("--host", default="127.0.0.1", help="Host address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Port number (default: 5000)")
    args = parser.parse_args()

    if args.reset:
        from app.config import Config
        if os.path.exists(Config.DATABASE_PATH):
            os.remove(Config.DATABASE_PATH)
            print("   Database reset.")
        args.seed = True

    if args.seed or args.seed_only:
        run_seed()

    if args.seed_only:
        return

    from main import app
    print(f"   Starting KenHut OS on http://{args.host}:{args.port}")
    print(f"   Press Ctrl+C to stop\n")
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
