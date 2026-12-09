# Payroll Output 계약 v0.1 — 동적 열을 가진 단일 급여대장

> 현재 구현은 **출력 전용**이다. 지급액·보험료·초과근무수당을 계산하거나 급여를 승인하지 않는다. 입력은 이미 계산·검토된 **금액 항목**이고, 결산·지급 준비를 의미하지 않는다.

## 결과

- 고정 파일명: `payroll-result.xlsx`
- 시트: **`PAYROLL` 하나**
- 헤더: 1행 **항목 그룹**, 2행 **항목명**. 그룹별 해당 열이 2개 이상이면 1행을 병합한다.
- 직원별 1행. 입력 직원 순서를 그대로 유지한다.
- 통상적인 고정 열: `employee_id`, `기본급`, `지급합계`, `공제합계`, `실지급액`, `검토상태`. 직원명이 하나라도 있으면 직원명 열도 생성.
- 열 그룹 순서: **직원정보 → 기본급 → 고정수당 → 초과근무수당 → 성과급 → 지급합계 → 공제 → 공제합계 → 실지급액 → 검토**.

> **사업주 비용 분리:** [사업주 산재보험 계약](EMPLOYER-INSURANCE.md). 관리자용 `PAYROLL`의 기본 `gross_pay`, `deduction_total`, `net_pay`는 **근로자 금액**이다. 명시적 `employer_industrial_by_employee`를 전달한 경우에만 별도 `사업주 부담·회사 전용`의 동적 산재보험료 열과 `회사 비용(확인분)` 열을 만든다. 여기서 회사 비용은 **세전 지급합계+산재보험료만 확인된 금액**이므로 전체 인건비가 아니다. 직원별 `build_employee_payroll_view()`는 사업주 비용 열을 제외한다. 관리자 파일 자체를 직원에게 전달하지 않는다.

**검토 플래그 기준:** 통합 Payroll Flow는 `review_reasons_by_employee`에 **근로자 부담 4대보험 관련 확인사항·소득세/지방소득세 확인사항만** 전달한다. 미해당 수당·기타 공제 공란 자체는 경고가 아니다. 독립 Preview 기본 호출은 호환성 유지 목적의 이전 플래그를 보존한다.

## 기계 판독용 사본 `payroll-register.json` (선택)

Tool CLI의 `steps`에 `register`를 넣으면 같은 실행 폴더에 `payroll-register.json`을 만든다. 내용은 `build_payroll_register()` 결과의 `columns`·`rows`·`review_flags`를 그대로 옮긴 것이며 금액을 새로 계산하지 않는다. 최상위 필드: `schema_version`, `tool`, `artifact="payroll-register"`, `run_id`, `payroll_period`, `period_from`, `period_to`, `approval_state="NOT_APPROVED"`, `register_schema_version`, `columns`, `rows`, `review_flags`, `totals_are_provisional`, `employer_cost_scope`, `employer_cost_complete`, `source_sha256_by_role`.

- 항목 열의 `key`는 `<source>:<item_id>`로 고정이다(`fixed_allowances`, `overtime_allowances`, `performance_bonuses`, `deductions`). 표시명이 바뀌어도 `key`는 유지된다.
- 행의 공란(`null`)은 XLSX 공란과 같다. 금액 0과 미확인을 구분하지 않으므로 소비자가 0으로 바꾸어 확정하면 안 된다.
- 관리자 전용 열(`employer_industrial`, `known_company_outlay`)이 있으면 그대로 포함된다. 직원용 공유 금지 규칙은 XLSX와 같다.

## 변동 열 생성 규칙

1. 전체 직원의 각 지급·공제 항목을 `(group, item_id)`로 식별한다.
2. **한 명이라도 금액이 0이 아니면 열을 생성**한다. 50명 중 1명만 자격수당을 받으면 자격수당 열이 나타난다.
3. 전원 0원이거나 해당 항목 자체가 없으면 **그 열은 생성하지 않는다**.
4. 생성된 열에서 미해당자 또는 금액 0인 사람의 셀은 **공란**이다. 금액 0과 확인되지 않은 금액은 입력 단계에서 구분해야 한다.
5. 음수 소급정산액도 유효한 금액이므로 열을 만든다.
6. 같은 `item_id`의 다른 `level`은 **같은 열**에 합산 전의 개인별 확정 금액을 표시한다. `level`별 열을 따로 만들지 않는다.
7. 같은 그룹의 서로 다른 ID가 같은 표시명을 갖는다면 열 제목에 `[ID]`를 추가한다.
8. 열 순서는 그룹 안에서 `item_id` 문자순으로 고정한다. 월에 따라 실제 발생 항목이 달라지므로 열 수는 변경될 수 있다.

## 출력 모델

`build_payroll_register(rows)`는 직원 dict 행 리스트를 받는다.

```python
{
  "employee_id": "E001",
  "employee_name": "가상직원",    # 선택
  "base_pay": 3000000,
  "fixed_allowances": [
    {"item_id": "002", "label": "식대", "amount": 200000}
  ],
  "overtime_allowances": [
    {"item_id": "OT", "label": "연장근로수당", "amount": 45000}
  ],
  "performance_bonuses": [
    {"item_id": "B01", "label": "프로젝트 성과급", "amount": 300000}
  ],
  "deductions": [
    {"item_id": "NPS", "label": "국민연금", "amount": 150000}
  ],
  "earnings_complete": True,
  "deductions_complete": False
}
```

- 각 리스트에 항목이 없어도 `[]`이다. `earnings_complete`와 `deductions_complete`는 **반드시 명시적 참/거짓**이어야 한다.
- 금액은 원 단위 정수 또는 정수 Decimal 문자열만 허용한다. `None`은 금액 항목에 허용하지 않는다. 입력된 돈은 출력기가 추정하지 않는다.
- 같은 직원/그룹 내 중복 `item_id`는 차단한다. **원장 항목의 합산은 upstream 계산 모듈 책임**이다.
- 한 그룹 내 같은 `item_id`의 표시명 불일치도 차단한다.
- **통합 Payroll Flow**는 `show_partial_totals=True`로 이미 계산된 지급·공제 항목의 합계(`gross_pay`, `deduction_total`, `net_pay`)를 **잠정 금액**으로 표시한다. 금액이 없는 개별 항목은 종전처럼 공란이다.
- 계산되지 않은 항목과 *확인된 0원*은 구분해야 한다. 기존 `earnings_complete`/`deductions_complete` 상태가 거짓이면 `review_flags[employee_id]`에 `EARNINGS_UNVERIFIED`/`DEDUCTIONS_UNVERIFIED`를 남기고 `검토상태=검증요청 · 잠정합계`로 표시한다. 이때 순지급액은 **현재까지의 후보 항목으로 계산한 차액**이지 지급확정액이 아니다.
- **구형 독립 Preview 호환:** `build_payroll_register(rows)`의 기본값은 `show_partial_totals=False`로 유지된다. 이 모드에서는 미완료 합계를 공란으로 두어 기존 외부 호출과 테스트를 보존한다.
- 완결 자료라고 표시된 금액도 `REVIEW_REQUIRED`이며 결과의 `approval_state=NOT_APPROVED`는 변하지 않는다. **실제 송금/신고 승인 기능은 없다.**

```python
from bhandara.payroll.output import build_payroll_register
from bhandara.payroll.output_excel import write_payroll_result_xlsx

view = build_payroll_register(rows, show_partial_totals=True)  # 통합 Flow의 잠정 합계
write_payroll_result_xlsx(view, "/path/to/empty-existing-directory/payroll-result.xlsx")
```

**현행:** 관련 계산·검토 기능과 Payroll JSON CLI, Portfolio Workflow가 구현되었습니다. 실제 지급 승인은 없으며 Gearbox/Hermes·Slack 연결은 별도 단계입니다.

## 현행 Payroll 연결

PR #78까지 7개 Excel Reader 및 검토 코어가 독립 JSON Tool CLI에 결합됐고, PR #80에서는 명시적 Tool 간 Workflow 인계를 구현했습니다. 급여대장에 표시되는 금액의 지급합계·공제합계·실지급 차액은 잠정치이며 지급승인이 아닙니다.

관리자용 산재보험·회사 비용(확인분)은 직원 지급·공제 금액에서 제외합니다. Worktime 근무 사실만으로 지급을 승인하지 않으며, 외부 인증·실지급·신고는 범위 밖입니다.

테스트: `python3 -B bhandara/_tests/run.py` / [최신 운영 연결](../OPERATIONS-HANDOFF-2026-11-20.md).
