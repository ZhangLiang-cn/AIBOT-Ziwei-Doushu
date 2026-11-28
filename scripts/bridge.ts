/* 紫微斗数本地计算桥接。通过标准输入接收资料，通过标准输出返回计算结果。 */
import fs from 'node:fs';
import { generateChart, setBrightnessSchool } from './lib/ziwei/algorithm';
import { detectPatterns, getMingGongSummary } from './lib/ziwei/workbuddy-patterns';
import { calculateTrueSolarTime, resolveZiweiDayOffset, shiftGregorianDate, isValidGregorianDate } from './lib/ziwei/true-solar-time';
import { lunarToSolar } from './lib/ziwei/lunar-solar';
import { SCHOOL_DEFAULT_CONFIG } from './lib/ziwei/school-config';
import { getLiuNianSiHua, getSiHuaByStem } from './lib/ziwei/sihua';
import { searchClassics, ALL_BOOKS } from './lib/classics/index';
import { STAR_IN_FUQI_GU } from './lib/ziwei/heming-knowledge';

const raw = fs.readFileSync(0, 'utf8');
if (!raw.trim()) throw new Error('未收到出生资料，请通过当前 WorkBuddy 对话传入本次填写的信息。');
const data = JSON.parse(raw);
const config={...SCHOOL_DEFAULT_CONFIG,...(data.school||{})};
const allowed=['brightnessSchool','leapMonth','lateZishi'];
for(const k of Object.keys(data.school||{}))if(!allowed.includes(k)) throw Error(`排盘口径 ${k} 当前不支持，不能静默忽略`);
setBrightnessSchool(config.brightnessSchool);

function makeChart(src:any){
  if(!src||!Number.isInteger(src.year)||!Number.isInteger(src.month)||!Number.isInteger(src.day))throw Error('需要有效出生年月日');
  let dt={year:src.year,month:src.month,day:src.day};
  if(src.calendar==='lunar'){
    const translated=lunarToSolar(src.year,src.month,src.day,Boolean(src.leapMonth));
    if(!translated)throw Error('农历日期不合法，请核对年份、月份、日期及闰月信息');
    dt=translated;
  }
  if(!isValidGregorianDate(dt.year,dt.month,dt.day))throw Error('出生日期不存在');
  if(!['male','female'].includes(src.gender))throw Error('完整排盘需要选择男或女的排盘口径');
  if(!Number.isInteger(src.clockHour)||src.clockHour<0||src.clockHour>23||!Number.isInteger(src.clockMinute)||src.clockMinute<0||src.clockMinute>59)throw Error('完整排盘需要有效的出生时间，格式为 HH:mm');
  if(src.longitude!==undefined && (typeof src.longitude !=='number'||src.longitude < -180||src.longitude>180))throw Error('出生经度须在 -180..180 范围');
  const solar=calculateTrueSolarTime({...dt,clockHour:src.clockHour,clockMinute:src.clockMinute,longitude:src.longitude,utcOffsetMinutes:src.utcOffsetMinutes});
  const offset=resolveZiweiDayOffset(solar,config.lateZishi);
  const adjusted=shiftGregorianDate(dt,offset);
  const birth={...adjusted,hour:solar.branch,gender:src.gender,name:'',province:'',city:'',longitude:src.longitude,
    origInput:{...dt,clockHour:src.clockHour,clockMinute:src.clockMinute}};
  const chart=generateChart(birth,{leapMonth:config.leapMonth});
  const patterns=detectPatterns(chart);
  const summary=getMingGongSummary(chart);
  return {chart,patterns,summary,clock:{entered:dt,solar,dayOffset:offset,appliedDate:adjusted},school:{brightnessSchool:config.brightnessSchool,leapMonth:config.leapMonth,lateZishi:config.lateZishi}};
}
function run(){
  if(data.action==='classics'){
    const q=String(data.query||'').trim();if(!q)throw Error('古籍检索需要关键词');
    return {action:'classics',query:q,hits:searchClassics(q,Math.min(50,Math.max(1,Number(data.limit||15)))),books:ALL_BOOKS.map(b=>({title:b.title,slug:b.slug}))};
  }
  const me=makeChart(data.birth);
  const year=Number(data.year||new Date().getFullYear());
  if(!Number.isInteger(year)||year<1900||year>2150)throw Error('流年年份不合法');
  const annual=getLiuNianSiHua(year);
  const natal=getSiHuaByStem(me.chart.lunarInfo.yearStem);
  const output:any={action:data.action||'chart',engine:'AIBOT 紫微斗数计算核心',engineVersion:'固定版本',chart:me.chart,
    patterns:me.patterns,summary:me.summary,clock:me.clock,school:me.school,
    transforms:{natal,annual,year}};
  if(data.action==='heming'){
    if(!data.partner)throw Error('合盘缺少第二个人出生资料');
    const other=makeChart(data.partner);
    const get=(c:any,n:string)=>c.chart.palaces.find((p:any)=>p.name.includes(n));
    const sum=(c:any,n:string)=>get(c,n)?.stars.filter((s:any)=>s.type==='major').map((s:any)=>s.name)||[];
    const a=sum(me,'夫妻'),b=sum(other,'夫妻');
    output.partner=other;output.comparison={firstFuqiStars:a,secondFuqiStars:b,firstFudeStars:sum(me,'福德'),secondFudeStars:sum(other,'福德'),
      knowledge:a.concat(b).filter((v:string,i:number,arr:string[])=>arr.indexOf(v)===i).map((name:string)=>({star:name,summary:STAR_IN_FUQI_GU[name]?.summary||'该星曜暂无专门收录的夫妻宫说明'})),
      caveat:'本功能根据双方实际命盘进行宫位与星曜结构对照，不生成缺乏计算依据的匹配百分比。'};
  }
  return output;
}
try {
  const result=run();
  process.stdout.write(JSON.stringify(result));
} catch(e:any) {
  process.stderr.write(JSON.stringify({ok:false,error:e?.message||String(e)}));
  process.exitCode=2;
}
