import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
from zipfile import ZipFile
from examples.fixture import build, intent, replacement
from examples.demo import demo
from atlas.archive import Board, Archive, load, dump, canonical
from atlas.contract import compile_plan, token, resolve, execute, eco_diff
from atlas.intake import brief
from atlas.verify import compare, mutate, judge, native_diff
from atlas.native import input_digest


class Acceptance(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.source=self.root/"base.epro2"
        build(self.source)
        self.b=Board(Archive(self.source),"Bench")
        self.plan=compile_plan(self.b,intent())
        self.frozen=self.root/"plan.json"
        dump(self.frozen,self.plan)
        self.target=self.root/"candidate.epro2"

    def check(self):
        execute(self.b,self.plan,self.target)
        outcome,delta=compare(self.b,self.plan,Archive(self.target))
        self.assertTrue(outcome["ok"])
        return delta

    def test_copy_and_probe(self):
        delta=self.check()
        self.assertEqual(len(delta),11)
        tests=mutate(self.b,self.plan,delta)
        self.assertEqual((tests["positives"],tests["failed"]),(28,[]))
        same=next(t for t in tests["trials"] if t["name"].startswith("same-count"))
        self.assertIn("R1.",same["missing"][0])
        self.assertIn("Q1.Footprint",same["extra"][0])
        self.assertEqual(self.source.read_bytes(),self.b.arc.contents)

    def test_weakened_rule_blocks(self):
        def count_only(b,p,d):
            return {"ok":len(d)==11,"extra":[],"missing":[]}
        proof=mutate(self.b,self.plan,self.check(),grader=count_only)
        self.assertFalse(proof["ok"])
        self.assertIn("same-count Q1",proof["failed"])
        self.assertGreater(proof["falseNegatives"],0)

    def test_plan_changes_rejected(self):
        bad=deepcopy(self.plan)
        bad["changes"][0]["value"]="arbitrary"
        altered=self.root/"tampered.json"
        dump(altered,bad)
        for digest in [token(self.plan),token(bad)]:
            with self.assertRaises(ValueError):
                resolve(self.source,altered,digest)

    def test_changed_source(self):
        self.check()
        with self.assertRaises(ValueError):
            resolve(self.target,self.frozen,token(self.plan))

    def test_source_never_overwritten(self):
        with self.assertRaises(FileExistsError):
            execute(self.b,self.plan,self.source)

    def test_same_name_pin_swap(self):
        build(self.target,mirrored=True)
        b=Board(Archive(self.target),"Bench")
        plan=compile_plan(b,intent())
        self.assertEqual(set(plan["hazards"][0]["padDelta"]),{"1","2"})
        dump(self.root/"blocked.json",plan)
        with self.assertRaises(ValueError):
            resolve(self.target,self.root/"blocked.json",token(plan))

    def test_refuse_scope_creep(self):
        for bad in [dict(protect=["R2"]),dict(sync=[dict(refs=["Y1"],fields=["Footprint"])]),
                    dict(sync=[dict(refs=["R1","R1"],fields=["阻值标注"])]),dict(ignore=["Q1"])]:
            with self.assertRaises(ValueError):
                compile_plan(self.b,dict(intent(),**bad))

    def test_replacement_device_and_bom(self):
        plan=compile_plan(self.b,replacement())
        execute(self.b,plan,self.target)
        b=Board(Archive(self.target),"Bench")
        for x in b.pair("R1"):
            self.assertEqual("dev-alt",x.link("Device"))
            self.assertEqual(x.attributes["BOM_Supplier Part"],"EX-ALT")
            self.assertEqual(x.link("Footprint"),"fp")
        result,delta=compare(self.b,plan,b.arc)
        self.assertTrue(result["ok"])
        self.assertTrue(mutate(self.b,plan,delta)["ok"])

    def test_unapproved_replacement(self):
        for key,val in [("approval","unknown"),("device","dev-R1"),("evidence",""),("package","sot")]:
            task=replacement()
            task["replace"][0][key]=val
            with self.assertRaises(ValueError):
                compile_plan(self.b,task)

    def test_unrelated_document(self):
        delta=self.check()
        key=("BOARD","board","META","META")
        delta[key]=dict(self.b.arc.rows[key],title="unknown")
        self.assertFalse(judge(self.b,self.plan,delta)["ok"])

    def test_attachment_injection(self):
        self.check()
        with ZipFile(self.target,"a") as z:
            z.writestr("other.txt","unexpected")
        self.assertFalse(compare(self.b,self.plan,Archive(self.target))[0]["ok"])

    def test_eco_same_count(self):
        header="变更\t动作\t对象\t导入前\t导入后\n"
        data="".join(f'✓\t新增属性\t{c["ref"]}:{c["field"]}\t\t{c["value"]}\n' for c in self.plan["changes"][1:])
        file=self.root/"eco.csv"
        file.write_text(header+data+"✓\t修改封装\tQ1:封装\told\tnew\n",encoding="utf16")
        result=eco_diff(file,self.plan)
        self.assertEqual(result["checked"],11)
        self.assertEqual(result["extra"],["Q1:封装"])
        self.assertEqual(result["missing"],["R1:阻值标注"])

    def test_host_brief(self):
        view=brief(self.b,"同步 R5 的阻值标注，保留 Q1")
        self.assertEqual(sorted(view["parts"]),["Q1","R5"])
        self.assertEqual(view["parts"]["R5"]["sch"]["阻值标注"],"5 kΩ")

    def test_native_index_digest_covers_files(self):
        path=self.root/"A.eprj3"
        path.write_text("{}")
        (self.root/"pcb").mkdir()
        member=self.root/"pcb/A.epcb2"
        member.write_text("alpha")
        before=input_digest(path)
        member.write_text("beta")
        self.assertNotEqual(before,input_digest(path))

    def test_demo(self):
        with redirect_stdout(StringIO()):
            demo(self.root/"out")
        for folder in ["normal","same","replacement","extra"]:
            report=(self.root/"out"/folder/"report.html").read_text("utf8")
            self.assertIn("<svg",report)
            self.assertNotIn("<script",report)

