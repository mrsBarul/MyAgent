"""Live ReAct-style tool loop managed by OpenAI Agents SDK."""
import os
from pathlib import Path
from engine import audit, plan, search

async def live(history):
    from agents import Agent, Runner, function_tool, set_tracing_disabled
    set_tracing_disabled(True)
    trace=[]
    def record(name, args, fn):
        try: out=fn(*args)
        except ValueError as e: out={'error':str(e)}
        trace.append({'tool':name,'args':list(args),'result':out})
        return out
    @function_tool
    def audit_schedule(start: str, end: str) -> dict:
        """Find scheduled workflow runs on non-working days; ISO start and end inclusive."""
        return record('audit_schedule',(start,end),audit)
    @function_tool
    def search_policy(query: str) -> list:
        """Retrieve relevant local policy passages and their KB identifiers."""
        return record('search_policy',(query,),search)
    @function_tool
    def make_plan(start: str, end: str) -> dict:
        """Produce read-only proposals for rescheduling; ISO dates inclusive."""
        return record('make_plan',(start,end),plan)
    skill=(Path(__file__).parent/'skills'/'holiday_audit.md').read_text(encoding='utf-8')
    agent=Agent(name='FlowGuard',model=os.getenv('OPENAI_MODEL','gpt-4.1-mini'),instructions='Ты русскоязычный агент аудита автоматизаций. Используй инструменты для фактов. Не выдавай учебные данные за официальные. Не раскрывай внутренние рассуждения, показывай результаты инструментов.\n'+skill,tools=[audit_schedule,search_policy,make_plan])
    result=await Runner.run(agent,input=history,max_turns=10)
    return {'answer':str(result.final_output),'trace':trace,'mode':'live'}
