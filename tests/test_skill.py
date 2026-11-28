import json, pathlib, sys, re, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run

class CheckZiweiSkill(unittest.TestCase):
    def test_metadata_is_chinese_only_for_display(self):
        text=(ROOT/'SKILL.md').read_text(encoding='utf-8')
        front=text.split('---',2)[1]
        self.assertIn('display_name: 紫微斗数',front)
        self.assertIn('description:',front)
        self.assertNotIn('display_name_en',front)
        self.assertNotIn('description_en',front)
        self.assertIn('examples_zh:',front)
        self.assertNotIn('examples_en:',front)
        self.assertNotIn('\nexamples:',front)
        self.assertIn('description_zh',front)
        desc=re.search(r'^description:\s*"(.*)"$',front,re.M).group(1)
        self.assertNotRegex(desc,r'[A-Za-z]')
        self.assertNotIn('开源',desc)
        self.assertNotIn('GitHub',desc)

    def test_install_prompt_precedes_birth_questions(self):
        text=(ROOT/'SKILL.md').read_text(encoding='utf-8')
        self.assertLess(text.index('阶段一：依赖安装确认'),text.index('阶段二：出生资料弹窗一'))
        self.assertLess(text.index('阶段二：出生资料弹窗一'),text.index('阶段三：出生资料弹窗二'))
        self.assertIn('一键安装',text)
        self.assertIn('暂不安装',text)

    def test_fictional_address_only(self):
        text=(ROOT/'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('北京市—朝阳区',text)
        for private_example in ('甘肃省','陇南市','礼县'):
            self.assertNotIn(private_example,text)

    def test_no_document_output(self):
        text=(ROOT/'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('不生成测算文档',text)
        self.assertIn('禁止生成 PDF',text)
        self.assertFalse((ROOT/'scripts'/'pdf_report.py').exists())
        runtext=(ROOT/'scripts'/'run.py').read_text(encoding='utf-8')
        self.assertNotIn('--output-dir',runtext)
        self.assertNotIn('write_text(',runtext)
        self.assertIn('sys.stdin',runtext)

    def test_bridge_uses_stdin_stdout(self):
        text=(ROOT/'scripts'/'bridge.ts').read_text(encoding='utf-8')
        self.assertIn("fs.readFileSync(0, 'utf8')",text)
        self.assertIn("process.stdout.write(JSON.stringify(result))",text)
        self.assertNotIn("fs.writeFileSync(outputPath",text)
        self.assertNotIn("--output",text)

    def test_input_solar(self):
        r=run.norm({'action':'chart','birth':{'date':'2000-08-06','time':'09:30','gender':'女','calendar':'公历'}})
        self.assertEqual(r['birth']['clockHour'],9)
        self.assertEqual(r['birth']['clockMinute'],30)
        self.assertEqual(r['birth']['gender'],'female')
        self.assertEqual(r['birth']['calendar'],'solar')

    def test_input_pm(self):
        r=run.norm_birth({'date':'1990-06-15','time':'下午2:30','gender':'男'})
        self.assertEqual(r['clockHour'],14)

    def test_input_invalid(self):
        with self.assertRaises(ValueError):
            run.norm_birth({'date':'2026-02-30','time':'08:30','gender':'男'})

    def test_lunar_leap(self):
        r=run.norm_birth({'date':'2023-02-09','time':'08:30','calendar':'农历','leapMonth':True,'gender':'男'})
        self.assertTrue(r['leapMonth'])
        self.assertEqual(r['calendar'],'lunar')

    def test_pair(self):
        p={'date':'1990-06-15','time':'08:30','gender':'男'}
        x=run.norm({'action':'heming','birth':p,'partner':dict(p,gender='女')})
        self.assertEqual(x['action'],'heming')
        self.assertEqual(x['partner']['gender'],'female')

    def test_classics_without_birth(self):
        x=run.norm({'action':'classics','query':'紫微'})
        self.assertEqual(x['query'],'紫微')

    def test_output_framework_has_twelve_palaces(self):
        text=(ROOT/'references'/'分析框架.md').read_text(encoding='utf-8')
        for palace in ('命宫','兄弟宫','夫妻宫','子女宫','财帛宫','疾厄宫','迁移宫','交友/仆役宫','官禄宫','田宅宫','福德宫','父母宫'):
            self.assertIn(palace,text)

    def test_legal_notice_is_separate_from_skill_description(self):
        text=(ROOT/'references'/'技术许可与致谢.md').read_text(encoding='utf-8')
        self.assertIn('MIT',text)
        skill=(ROOT/'SKILL.md').read_text(encoding='utf-8')
        front=skill.split('---',2)[1]
        self.assertNotIn('MIT',front)
        self.assertNotIn('GitHub',front)

if __name__=='__main__':
    unittest.main()
