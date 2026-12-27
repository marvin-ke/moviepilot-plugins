"""Isolated, fixed-origin browser check-in. Credentials enter only over stdin."""
import contextlib
import json
import logging
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import time
from datetime import datetime
from urllib.parse import urlsplit,parse_qs
from zoneinfo import ZoneInfo

DEPS=Path('/config/custom-site-login/checkin-deps-v1')
TZ=ZoneInfo('Asia/Shanghai')

def request_window(start_day, deadline, now, monotonic):
    if now.date().isoformat()!=start_day:return '北京时间已跨日，停止本轮提交'
    if monotonic>=deadline:return '本轮执行超时，停止提交'
    return ''

def quota_exhausted(text):
    return any(word in str(text) for word in ('次数已用完','次数超限','验证码获取次数超限','今日验证码已达上限'))

def route_request(route,checkin,*,read_only,captcha_authorized,actions,server_failure,start_day,deadline,current,monotonic,reply_ctx=None):
    req=route.request;u=urlsplit(req.url);q=parse_qs(u.query)
    if u.scheme in ('data','blob'):return route.continue_()
    is_reply_post=(u.path=='/forum.php' and q.get('mod')==['post'] and q.get('action')==['reply'])
    protected=q.get('mod')==['captcha'] or q.get('ac')==['sign_v2'] or is_reply_post
    if protected:
        reason=request_window(start_day,deadline,current,monotonic)
        if reason:
            server_failure.update(reason=reason);return route.abort()
    r_auth=bool(reply_ctx and reply_ctx.get('authorized'))
    r_fid=reply_ctx.get('fid') if reply_ctx else None
    r_tid=reply_ctx.get('tid') if reply_ctx else None
    allowed=checkin.allowed_request(
        req.url,req.method,
        read_only=read_only,authorised=captcha_authorized,counts=actions,
        reply_authorized=r_auth,reply_fid=r_fid,reply_tid=r_tid,
    )
    if allowed:
        kind = checkin.request_kind(req.url, req.method)
        if kind in checkin.REQUEST_STEPS:
            actions[kind] += 1
        if is_reply_post and req.method not in ('GET','HEAD'):
            actions['reply_submissions']=actions.get('reply_submissions',0)+1
        return route.continue_()
    return route.abort()


def observe_response(response, label, server_failure):
    if response.status != 200:
        server_failure['reason'] = f'{label}接口 HTTP {response.status}'
    try:
        value = response.json()
    except Exception:
        server_failure.setdefault('reason', label + '接口未返回有效 JSON')
        return
    if not isinstance(value, dict):
        server_failure.setdefault('reason', label + '接口返回格式异常')
        return
    if quota_exhausted(str(value.get('message') or '')[:160]):
        server_failure.update(reason='站点验证码配额已用完，停止当日提交', stop=True)
    elif value.get('data') == 'failure' or value.get('code') not in (0, 200, '0', '200', None):
        server_failure.setdefault('reason', label + '未成功')

def _atomic_write_json(path,data):
    path.parent.mkdir(mode=0o700,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='.tmp-',delete=False) as handle:
        os.chmod(handle.name,0o600)
        json.dump(data,handle,ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
        tmp_name=handle.name
    os.replace(tmp_name,path)

def execute(payload):
    sys.path.insert(0,str(DEPS))
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import checkin
    import sehuatang
    from captcha_solver import CaptchaSolver
    from cloakbrowser import launch
    candidate=payload['candidate'];uid=str(payload['uid']);proxy=payload.get('proxy')
    if not uid.isdigit() or not proxy:raise ValueError('required account/proxy missing')
    origin=sehuatang.origin_for_cookies(candidate['cookies'])
    read_only=bool(payload.get('read_only'));captcha_authorized=False;permit=payload.get('retry_permit') or {}
    reply_cfg=payload.get('reply_config') or {}
    reply_enabled=bool(reply_cfg.get('enabled'))
    reply_fid=str(reply_cfg.get('fid') or '141').strip() or '141'
    if not reply_fid.isdigit():reply_fid='141'
    checkpoint_path=Path(f'/config/sehuatangsign/checkin-checkpoint-{uid}.json')
    checkpoint=json.loads(checkpoint_path.read_text()) if checkpoint_path.exists() else {}
    if not isinstance(checkpoint,dict):raise ValueError('invalid checkpoint')
    start_day=datetime.now(TZ).date().isoformat();deadline=time.monotonic()+min(230,int(payload.get('timeout',180))-8)
    stages=[];browser=None;context=None;before=None;money_before=None;stage='launch'
    def now():return datetime.now(TZ)
    def check_deadline():
        if time.monotonic()>deadline:raise TimeoutError('deadline')
        if now().date().isoformat()!=start_day:raise RuntimeError('Beijing day changed')
    def safe_page(page):
        check_deadline();u=urlsplit(page.url)
        if u.scheme!='https' or u.hostname not in ('sehuatang.org','www.sehuatang.org'):raise ValueError('foreign origin')
    def snapshot(page):
        safe_page(page);result=checkin.parse_snapshot(page.content(),uid)
        if not result['authenticated']:raise ValueError('account not verified')
        return result
    def visit(page,path):
        check_deadline();response=page.goto(origin+path,wait_until='domcontentloaded',timeout=25000)
        if not response or response.status!=200:raise RuntimeError('page not available')
        safe_page(page);page.wait_for_timeout(500)
    def balance(page):
        visit(page,'home.php?mod=spacecp&ac=credit&op=base')
        parsed=sehuatang.parse_page(page.content().encode())
        if not parsed['logged_in'] or parsed['uid']!=uid:raise ValueError('balance account not verified')
        return parsed['money']
    actions={'captcha_requests':0,'captcha_submissions':0,'sign_requests':0,'reply_submissions':0};server_failure={}
    sign_response_seen=False
    reply_ctx={'authorized':False,'fid':reply_fid,'tid':None,'response_status':None,'response_text':''}
    def route(route):
        return route_request(route,checkin,read_only=read_only,captcha_authorized=captcha_authorized,actions=actions,server_failure=server_failure,start_day=start_day,deadline=deadline,current=now(),monotonic=time.monotonic(),reply_ctx=reply_ctx)
    try:
        if not read_only:
            stage='recognition_setup';solver=CaptchaSolver();solver.prepare_click_recognizer(proxy=proxy)
        stage='launch'
        browser=launch(headless=True,proxy=proxy,args=['--no-sandbox','--disable-dev-shm-usage'],locale='zh-CN',timezone='Asia/Shanghai')
        context=browser.new_context(viewport={'width':1100,'height':900},device_scale_factor=1)
        context.route('**/*',route)
        def response_observed(response):
            nonlocal sign_response_seen
            u=urlsplit(response.url);q=parse_qs(u.query)
            if u.path=='/forum.php' and q.get('mod')==['post'] and q.get('action')==['reply']:
                if u.hostname in ('sehuatang.org','www.sehuatang.org','sehuatang.net','www.sehuatang.net'):
                    reply_ctx['response_status']=response.status
                    try:
                        reply_ctx['response_text']=response.text()[:2500]
                    except Exception:
                        pass
                return
            kind = checkin.request_kind(response.url, response.request.method)
            if kind in checkin.REQUEST_STEPS:
                observe_response(response, checkin.STEP_LABELS[kind], server_failure)
                if kind == 'sign_requests':
                    sign_response_seen = True
        context.on('response',response_observed)
        cookies=[]
        for c in candidate['cookies']:
            if (c.get('domain') or '').lstrip('.').lower() not in ('sehuatang.org','www.sehuatang.org'):continue
            cookie={k:c[k] for k in ('name','value','domain')};cookie.update(path=c.get('path') or '/',secure=bool(c.get('secure')),httpOnly=bool(c.get('httpOnly')))
            cookies.append(cookie)
        context.add_cookies(cookies);page=context.new_page();page.set_default_timeout(5000)
        stage='balance_before'
        money_init=balance(page)
        forum_parsed={'logged_in':True,'uid':uid,'total':None,'money':money_init,'reward_time':None,'reward_amount':None,'reward_count':None,'rule_daily':False,'rule_amount':None,'rule_max':None}
        stage='daily_login'
        try:
            visit(page,'forum.php')
            forum_parsed=sehuatang.parse_page(page.content().encode())
        except Exception:pass
        stage='balance_before';money_before=balance(page)
        login_coin_delta=(money_before-money_init) if isinstance(money_init,int) and isinstance(money_before,int) else 0
        stage='checkin_before';visit(page,'plugin.php?id=dd_sign');before=snapshot(page)
        recovery=checkpoint.get('day')==start_day and checkpoint.get('uid')==uid and checkpoint.get('submission_started') and isinstance(checkpoint.get('money_before'),int) and isinstance(money_before,int) and money_before>checkpoint['money_before']
        if before['state'] not in ('signed','unsigned') and not recovery:raise ValueError('unknown check-in state')
        if before['state']=='unsigned' and not recovery:
            if read_only:raise RuntimeError('read-only verification found unsigned state')
            check_deadline();current=snapshot(page)
            if current['state']!='unsigned':raise ValueError('check-in state changed before action')
            if permit.get('day')!=start_day or permit.get('uid')!=uid or not isinstance(permit.get('number'),int) or not 1<=permit['number']<=5:raise ValueError('retry permit missing')
            checkpoint={'day':start_day,'uid':uid,'source':candidate['label'],'before':before,'money_before':money_before,'created_at':now().strftime('%Y-%m-%d %H:%M:%S'),'submission_started':True,'provenance':'atomic pre-submit snapshot','attempt_id':permit.get('id'),'attempts_started':permit.get('number')}
            checkpoint_path.parent.mkdir(mode=0o700,exist_ok=True)
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=checkpoint_path.parent,prefix='.checkpoint-',delete=False) as handle:
                os.chmod(handle.name,0o600);json.dump(checkpoint,handle,ensure_ascii=False);handle.flush();os.fsync(handle.fileno());temporary=handle.name
            os.replace(temporary,checkpoint_path)
            directory_fd=os.open(str(checkpoint_path.parent),os.O_RDONLY)
            try:os.fsync(directory_fd)
            finally:os.close(directory_fd)
            captcha_authorized=True
            stage='captcha';page.locator('#signin-btn').click(timeout=5000);page.wait_for_timeout(1200)
            check_deadline()
            snapshot(page)
            if quota_exhausted(page.locator('body').inner_text()):
                server_failure.update(reason='站点验证码配额已用完，停止当日提交', stop=True)
                raise RuntimeError('captcha quota')
            kind = solver.detect_captcha_type(page)
            stages.append(kind)
            if kind == 'none':
                if actions['captcha_requests']:
                    server_failure.setdefault('reason', '已请求验证码，未检测到可用的验证弹窗')
            else:
                methods = {
                    'slider': solver.solve_slider_captcha,
                    'drag_tile': solver.solve_slider_captcha,
                    'click': solver.solve_click_captcha,
                    'icon_click': solver.solve_icon_click_captcha,
                    'rotate': solver.solve_rotate_captcha,
                }
                if kind not in methods:
                    raise ValueError('unknown captcha type')
                # The page handles verification. Only credit and status confirm sign-in.
                methods[kind](page)
                page.wait_for_timeout(1500)
            # The page submits the sign-in asynchronously after verification.
            # Do not navigate away while that request is still pending.
            wait_until = min(deadline, time.monotonic() + 8)
            while (actions['captcha_submissions'] and not server_failure
                   and not sign_response_seen and time.monotonic() < wait_until):
                page.wait_for_timeout(200)
            page.wait_for_timeout(1500)
            after={'uid':uid,'authenticated':True,'state':'unknown','days':None,'reward_total':None}
        else:
            after=before
            if checkpoint.get('day')==start_day and checkpoint.get('uid')==uid and checkpoint.get('submission_started') and checkpoint.get('before',{}).get('state')=='unsigned':
                before=checkpoint['before'];money_before=checkpoint.get('money_before')
        captcha_authorized=False
        stage='balance_after'
        money_after=None
        for delay in (0,1500,3000):
            try:
                check_deadline()
                if delay:page.wait_for_timeout(delay)
                money_after=balance(page)
                if (isinstance(money_before,int) and isinstance(money_after,int) and money_after>money_before) or before.get('state')=='signed':break
            except Exception:pass
        if isinstance(money_before,int) and isinstance(money_after,int) and money_after>money_before:
            after=dict(after,uid=uid,authenticated=True)
        # Money confirms the reward, but the balance page does not contain sign-in counters.
        # Always refresh missing counters, including the successful money-increase branch.
        if (after.get('state')!='signed' or after.get('days') is None
                or after.get('reward_total') is None):
            try:
                visit(page,'plugin.php?id=dd_sign&_check='+str(time.time_ns()))
                observed=snapshot(page)
                after=observed
            except Exception:pass  # Counter lookup failure must not undo verified credited money.
        result=checkin.summarise(before=before,after=after,money_before=money_before,money_after=money_after,now=now(),source=candidate['label'],started_day=start_day)
        result['checkin_money_init']=money_init
        result['checkin_login_coin_delta']=login_coin_delta
        login_info={'confirmed':False,'amount':None,'time':None,'total':None}
        try:
            check_deadline()
            visit(page,'home.php?mod=spacecp&ac=credit&op=base')
            base_final=sehuatang.parse_page(page.content().encode())
            visit(page,'home.php?mod=spacecp&ac=credit&op=rule')
            rule_parsed=sehuatang.parse_page(page.content().encode())
            visit(page,'home.php?mod=spacecp&ac=credit&op=log&suboperation=creditrulelog')
            system_parsed=sehuatang.parse_page(page.content().encode())
            ev=sehuatang.evaluate([forum_parsed,base_final,rule_parsed,system_parsed],now())
            login_info={
                'confirmed':bool(ev.get('reward_confirmed')),
                'amount':ev.get('reward_amount') if ev.get('reward_confirmed') else (system_parsed.get('reward_amount') or rule_parsed.get('rule_amount')),
                'time':system_parsed.get('reward_time'),
                'total':ev.get('total'),
                'today_credit_reward':ev.get('today_credit_reward'),
            }
        except Exception:pass
        result['checkin_login_reward_confirmed']=bool(login_info.get('confirmed') or login_coin_delta>0)
        result['checkin_login_reward_amount']=login_info.get('amount') if login_info.get('amount') is not None else (login_coin_delta if login_coin_delta>0 else None)
        result['checkin_login_reward_time']=login_info.get('time')
        result['checkin_total_after']=login_info.get('total')
        result['checkin_today_credit_reward']=login_info.get('today_credit_reward')
        result['checkin_captcha_types']=stages
        decision=getattr(solver,'last_decision',{}) if 'solver' in locals() else {}
        if decision:
            decision['submission_blocked']=bool(not actions['captcha_submissions'] and decision.get('verification_started') and server_failure.get('reason'))
            result['checkin_recognition']=decision
        if not result['checkin_confirmed']:
            result['checkin_failure_reason']=checkin.recognition_failure_reason(decision,server_failure,actions)
            result['checkin_stop_for_day']=bool(server_failure.get('stop'))
        if not read_only and (
            result['checkin_confirmed']
            or actions.get('captcha_submissions', 0) == 0
            or server_failure.get('reason') in ('验证码校验未通过', '签到接口未成功')
        ):
            try:
                checkpoint_path.unlink(missing_ok=True)
            except Exception:
                pass
        result['checkin_read_only']=read_only
        if read_only and checkpoint.get('provenance'):
            result['checkin_provenance']={k:checkpoint.get(k) for k in ['provenance','counter_observed_at','money_observation','created_at'] if checkpoint.get(k)}
            result['checkin_evidence']+='；本次只读复核，未重新提交验证码。签到前计数观测：'+str(checkpoint.get('counter_observed_at') or checkpoint.get('created_at') or '检查点')
        result.update({'checkin_'+k:v for k,v in actions.items()})
        if result['checkin_confirmed']:
            proof=Path('/config/custom-site-login/proofs');paths=[]
            stem='sehuatang-'+now().strftime('%Y%m%d-%H%M%S')
            try:
                proof.mkdir(mode=0o700,exist_ok=True);proof.chmod(0o700)
                target=proof/(stem+'-balance.png');page.screenshot(path=str(target));target.chmod(0o600);paths.append(str(target))
            except Exception:result['checkin_proof_status']='unavailable'
            result['checkin_proofs']=paths

        if reply_enabled and not read_only and not server_failure.get('stop'):
            reply_info={'reply_enabled':True,'reply_status':'skipped','reply_confirmed':False,'reply_fid':reply_fid}
            reply_ckpt_path=Path(f'/config/sehuatangsign/reply-checkpoint-{uid}.json')
            reply_hist_path=Path(f'/config/sehuatangsign/reply-history-{uid}.json')
            try:
                reply_ckpt=json.loads(reply_ckpt_path.read_text()) if reply_ckpt_path.exists() else {}
                if not isinstance(reply_ckpt,dict):reply_ckpt={}
            except Exception:
                reply_ckpt={}
            try:
                reply_hist=json.loads(reply_hist_path.read_text()) if reply_hist_path.exists() else {}
                if not isinstance(reply_hist,dict):reply_hist={}
            except Exception:
                reply_hist={}
            recent_tids=[str(x) for x in (reply_hist.get('tids') or []) if str(x).isdigit()]
            recent_msgs=[str(x) for x in (reply_hist.get('messages') or []) if str(x).strip()]

            if reply_ckpt.get('day')==start_day and reply_ckpt.get('uid')==uid and (reply_ckpt.get('confirmed') or reply_ckpt.get('submission_started')):
                reply_info.update({
                    'reply_status':'already_replied',
                    'reply_confirmed':bool(reply_ckpt.get('confirmed',True)),
                    'reply_tid':reply_ckpt.get('tid'),
                    'reply_thread_title':reply_ckpt.get('thread_title'),
                    'reply_message':reply_ckpt.get('message'),
                    'reply_evidence':'今日已回帖（本地记录核验），跳过重复发帖',
                })
            else:
                try:
                    check_deadline()
                    money_before_reply=money_after if isinstance(money_after,int) else money_before
                    visit(page,f'forum.php?mod=forumdisplay&fid={reply_fid}&filter=author&orderby=dateline')
                    threads=page.evaluate('''() => {
                        const out = [];
                        const rows = document.querySelectorAll('tbody[id^="normalthread_"]');
                        for (const tb of rows) {
                            const tid = (tb.id || '').replace('normalthread_', '').trim();
                            if (!/^\\d+$/.test(tid)) continue;
                            const html = tb.innerHTML || '';
                            if (html.includes('folder_lock') || /已关闭|关闭的主题/.test(html)) continue;
                            const a = tb.querySelector('th a.s.xst') || tb.querySelector('th a[href*="viewthread"]') || tb.querySelector('th a[href*="thread-"]');
                            if (!a) continue;
                            const title = (a.textContent || '').replace(/\\s+/g, ' ').trim();
                            if (!title) continue;
                            out.push({tid, title: title.slice(0, 80)});
                            if (out.length >= 15) break;
                        }
                        return out;
                    }''')
                    if not isinstance(threads,list) or not threads:
                        reply_info.update({'reply_status':'failed','reply_error':f'版块 fid={reply_fid} 未找到可回复的最新帖子'})
                    else:
                        recent_set=set(recent_tids)
                        fresh_threads=[t for t in threads if str(t.get('tid')) not in recent_set]
                        pool=fresh_threads[:3] if fresh_threads else threads[:3]
                        random.shuffle(pool)
                        pool=pool+[t for t in threads if t not in pool][:4]
                        chosen_msg=sehuatang.pick_reply_message(reply_cfg.get('messages_text',''),recent_msgs)
                        attempted_submit=False
                        explicit_reject=False
                        last_reply_err=''
                        for cand in pool:
                            check_deadline()
                            cand_tid=str(cand.get('tid') or '').strip()
                            cand_title=str(cand.get('title') or '').strip()
                            if not cand_tid.isdigit():continue
                            reply_ctx['tid']=cand_tid
                            visit(page,f'forum.php?mod=viewthread&tid={cand_tid}')
                            form_ok=page.evaluate('''() => {
                                const f = document.querySelector('#fastpostform');
                                const msg = document.querySelector('#fastpostmessage');
                                const btn = document.querySelector('#fastpostsubmit');
                                return Boolean(f && msg && btn && !msg.disabled && !btn.disabled);
                            }''')
                            if not form_ok:
                                last_reply_err=f'帖子 #{cand_tid} 暂无快速回复框或需要回复权限'
                                continue
                            msg_box=page.locator('#fastpostmessage').first
                            msg_box.click(timeout=5000)
                            page.wait_for_timeout(600)
                            msg_box.fill(chosen_msg)
                            page.wait_for_timeout(800)

                            cap_state=page.evaluate('''() => {
                                const f = document.querySelector('#fastpostform');
                                if (!f) return {seccode: false};
                                const inputs = f.querySelectorAll('input[name="seccodeverify"], input[name="secanswer"]');
                                for (const inp of inputs) {
                                    const st = window.getComputedStyle(inp);
                                    if (st.display !== 'none' && st.visibility !== 'hidden' && inp.offsetParent !== null) {
                                        return {seccode: true, name: inp.name};
                                    }
                                }
                                return {seccode: false};
                            }''')
                            if isinstance(cap_state,dict) and cap_state.get('seccode'):
                                reply_info.update({'reply_status':'captcha_required','reply_tid':cand_tid,'reply_thread_title':cand_title,'reply_error':'该版块回帖触发了图形验证码或验证问答，暂未自动提交'})
                                break

                            try:
                                if page.locator('#captcha-wrap').is_visible():
                                    r_kind=solver.detect_captcha_type(page)
                                    if r_kind!='none':
                                        methods={'slider':solver.solve_slider_captcha,'drag_tile':solver.solve_slider_captcha,'click':solver.solve_click_captcha,'icon_click':solver.solve_icon_click_captcha,'rotate':solver.solve_rotate_captcha}
                                        if r_kind in methods:
                                            captcha_authorized=True
                                            try:
                                                methods[r_kind](page);page.wait_for_timeout(1200)
                                            finally:
                                                captcha_authorized=False
                            except Exception:
                                captcha_authorized=False

                            _atomic_write_json(reply_ckpt_path,{
                                'day':start_day,'uid':uid,'tid':cand_tid,'thread_title':cand_title,
                                'message':chosen_msg,'submission_started':True,'confirmed':False,
                                'created_at':now().strftime('%Y-%m-%d %H:%M:%S'),
                            })
                            reply_ctx['response_status']=None
                            reply_ctx['response_text']=''
                            reply_ctx['authorized']=True
                            attempted_submit=True
                            try:
                                page.locator('#fastpostsubmit').first.click(timeout=5000)
                                for _ in range(15):
                                    page.wait_for_timeout(300)
                                    if reply_ctx.get('response_status') is not None:
                                        page.wait_for_timeout(800)
                                        break
                            finally:
                                reply_ctx['authorized']=False

                            resp_txt=str(reply_ctx.get('response_text') or '')
                            dom_info=page.evaluate('''(snippet) => {
                                const ret = document.querySelector('#fastpostreturn');
                                const msgEl = document.querySelector('#messagetext');
                                const postList = document.querySelector('#postlist');
                                return {
                                    retText: ret ? (ret.textContent || '').trim() : '',
                                    msgText: msgEl ? (msgEl.textContent || '').trim() : '',
                                    hasSnippet: Boolean(postList && snippet && (postList.textContent || '').includes(snippet)),
                                };
                            }''',chosen_msg[:12])
                            ret_txt=str((dom_info or {}).get('retText') or '')
                            msg_txt=str((dom_info or {}).get('msgText') or '')
                            combined_txt=' '.join([resp_txt,ret_txt,msg_txt])
                            has_err=('errorhandle_fastpost' in resp_txt) or any(w in combined_txt for w in ('抱歉','您两次发表间隔','验证码','验证问答','没有权限','无权','主题已关闭','禁止','字数'))
                            has_ok=('succeedhandle_fastpost' in resp_txt) or any(w in combined_txt for w in ('回复发布成功','非常感谢')) or (bool((dom_info or {}).get('hasSnippet')) and actions.get('reply_submissions',0)>=1 and not has_err)

                            if has_err:
                                m_err=re.search(r"errorhandle_fastpost\([^,]+,\s*'([^']+)'",resp_txt)
                                last_reply_err=(m_err.group(1) if m_err else (ret_txt or msg_txt or '回帖被站点拒绝'))[:120]
                                explicit_reject=True
                                reply_info.update({'reply_status':'failed','reply_tid':cand_tid,'reply_thread_title':cand_title,'reply_error':last_reply_err})
                            elif has_ok:
                                reply_reward=None
                                try:
                                    money_after_reply=balance(page)
                                    if isinstance(money_before_reply,int) and isinstance(money_after_reply,int):
                                        d=money_after_reply-money_before_reply
                                        if d>0:
                                            reply_reward=d
                                            result['checkin_money_after']=money_after_reply
                                            if isinstance(result.get('checkin_money_before'),int):
                                                result['checkin_money_change']=money_after_reply-result['checkin_money_before']
                                except Exception:
                                    pass
                                _atomic_write_json(reply_ckpt_path,{
                                    'day':start_day,'uid':uid,'tid':cand_tid,'thread_title':cand_title,
                                    'message':chosen_msg,'submission_started':True,'confirmed':True,
                                    'reward_amount':reply_reward,'created_at':now().strftime('%Y-%m-%d %H:%M:%S'),
                                })
                                recent_tids=[x for x in recent_tids if x!=cand_tid]+[cand_tid]
                                recent_msgs=[x for x in recent_msgs if x!=chosen_msg]+[chosen_msg]
                                _atomic_write_json(reply_hist_path,{'tids':recent_tids[-200:],'messages':recent_msgs[-20:]})
                                reply_info.update({
                                    'reply_status':'confirmed','reply_confirmed':True,
                                    'reply_tid':cand_tid,'reply_thread_title':cand_title,
                                    'reply_message':chosen_msg,'reply_reward_amount':reply_reward,
                                    'reply_evidence':f'已在版块 fid={reply_fid} 帖子 #{cand_tid} 提交随机回复并核验成功',
                                })
                            else:
                                reply_info.update({'reply_status':'failed','reply_tid':cand_tid,'reply_thread_title':cand_title,'reply_error':f'未获取到回帖成功回执 (HTTP {reply_ctx.get("response_status")})'})
                            break

                        if not attempted_submit and reply_info.get('reply_status')=='skipped':
                            reply_info.update({'reply_status':'failed','reply_error':last_reply_err or f'版块 fid={reply_fid} 候选帖均不可回复'})
                        if (actions.get('reply_submissions',0)==0 or explicit_reject) and not reply_info.get('reply_confirmed'):
                            try:
                                reply_ckpt_path.unlink(missing_ok=True)
                            except Exception:
                                pass
                except Exception as r_exc:
                    reply_info.update({'reply_status':'failed','reply_error':f'{type(r_exc).__name__}: {str(r_exc)[:100]}'})
                    if actions.get('reply_submissions',0)==0:
                        try:
                            reply_ckpt_path.unlink(missing_ok=True)
                        except Exception:
                            pass
            result.update(reply_info)
        return result
    except Exception as exc:
        if not read_only and (
            actions.get('captcha_submissions', 0) == 0
            or server_failure.get('reason') in ('验证码校验未通过', '签到接口未成功')
        ):
            try:
                checkpoint_path.unlink(missing_ok=True)
            except Exception:
                pass
        # Never expose cookies, URLs containing auth, page content or exception strings.
        return {'day':now().date().isoformat(),'uid':uid,'checkin_checked_at':now().strftime('%Y-%m-%d %H:%M:%S'),'checkin_confirmed':False,'checkin_reward_confirmed':False,'checkin_status':'failed','checkin_error_type':type(exc).__name__,'checkin_error_detail':str(exc)[:120],'checkin_error_stage':stage,'checkin_failure_reason':server_failure.get('reason') or {'recognition_setup':'点选识别模型未通过启动检查，未获取验证码','launch':'浏览器启动失败','balance_before':'签到前余额或账号读取失败','checkin_before':'签到前状态不明确，未提交验证码','captcha':'验证码处理未完成','verify_signed':'签到结果未能核验','balance_after':'签到后余额核验失败'}.get(stage,'签到未完成'),'checkin_stop_for_day':bool(server_failure.get('stop')),'checkin_evidence':'浏览器签到未取得完整证据；保留独立登录结果','checkin_captcha_types':stages}
    finally:
        if context:
            try:context.close()
            except Exception:pass
        if browser:
            try:browser.close()
            except Exception:pass

if __name__=='__main__':
    payload=json.loads(sys.stdin.read(1024*1024))
    logging.basicConfig(level=logging.INFO,stream=sys.stderr)
    with contextlib.redirect_stdout(sys.stderr):
        try:result=execute(payload)
        except Exception as exc:result={'checkin_confirmed':False,'checkin_reward_confirmed':False,'checkin_status':'failed','checkin_error_type':type(exc).__name__}
    print(json.dumps(result,ensure_ascii=False))
