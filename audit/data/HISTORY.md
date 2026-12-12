# jrsonnet: история архитектурных решений (по git-истории)

Репозиторий: `<repo>`, ветка `pr-252`, HEAD `c6e9954a`, 1292 коммита.
Метод: только `git log/show/grep/ls-tree` и чтение рабочего дерева. cargo не запускался, сеть не использовалась.
Пометки: **[факт]** — видно в истории/дереве; **[вывод]** — моя интерпретация диффа; **[нет в истории]** — объяснения в коммитах/доках нет.

## 0. Общие наблюдения, важные для всего остального

- **Ветка `pr-252` = `master` + 8 невлитых коммитов.** merge-base с `master` — `06482670` (2026-10-10). В `master` есть один коммит, которого нет в HEAD: `593ddbc3` (2026-10-23, `build: update dependencies`). Все 8 коммитов PR имеют committer date 2026-12-11 (пересобраны/rebase), author date разные:
  - `39f1cf90` 2026-10-13 `refactor: drop peg parser` (тело: `fixup drop parser`)
  - `2c4d8c36` 2026-10-13 `perf: use arena in ir parser`
  - `6d019310` 2026-10-13 `feat: new gc`
  - `6ba72b91` 2026-10-13 `build: update dprint`
  - `2feb6eaf` 2026-10-13 `refactor: move jrsonnet to new gc`
  - `2f124e07` 2026-11-18 `build: use @deltarocks/raphus from npm`
  - `dee6e006` 2026-11-30 `feat: projections`
  - `c6e9954a` 2026-12-10 `feat: escape analysis`
- **Сообщения этих коммитов пустые** (только subject + `Change-Id` + `Signed-off-by`). Мотивации в них нет; всё, что ниже про «зачем», восстановлено из диффов и doc-комментариев.
- **Промежуточные коммиты PR не самодостаточны [факт по дереву]:**
  - `2c4d8c36` уже импортирует `crate::lir::{Code, CodeBuilder, ExprId, Spanned}` и `#[derive(Leaf)]` в `analyze.rs`, но `lir.rs` и `mod lir` появляются только в `2feb6eaf` (`git ls-tree 2c4d8c36` — файла нет).
  - `6d019310` меняет в `crates/jrsonnet-evaluator/Cargo.toml` зависимость `jrsonnet-gcmodule` → `jrsonnet-gc`, а код evaluator переезжает только в `2feb6eaf`.
  - `39f1cf90`, `6d019310`, `2feb6eaf` имеют один и тот же `Change-Id: I01c94cf4…` — т.е. это одна изначальная правка, разрезанная на части.
  Следствие: `git bisect` и «состояние evaluator между этими коммитами» неинформативны; осмысленные точки — `06482670` (до) и `2feb6eaf` (после).
- В `2feb6eaf` в корень добавлены файл `Trace` (0 байт, пустой) и бинарник `bindings/c/libjsonnet_test_file.o` — содержимого, фиксирующего контракты, в `Trace` нет.
- В `2feb6eaf` в корневой `Cargo.toml` попал `[patch.crates-io] stacker = { path = "../stacker" }` (путь вне репозитория); убран в `dee6e006` заменой на `jrsonnet-stacker = "0.1.23"`.

---

## 1. Evaluator: analyze / lir / prepared / arr::spec / static_shape / owned / ctx

### 1.1 Что было до: вычисление напрямую по AST

- `067b138a` (2020-05-29) — первый интерпретатор: `Val`, `FuncDesc`, `LazyVal` в `val.rs`, `Context(Rc<ContextInternals>)` в `ctx.rs`.
- До апреля 2026 `evaluate(ctx: Context, expr: &LocExpr/&Expr)` шёл `match` прямо по AST парсера (`Expr::Str`, `Expr::Arr`, …). На `1979dbda` (2026-04-05) контекст — это map имён:
  ```rust
  struct ContextInternal {
      dollar: Option<ObjValue>,
      sup_this: Option<SupThis>,
      bindings: FxHashMap<IStr, Thunk<Val>>,
      branch_point: Option<Context>,
  }
  ```
  (`git show 1979dbda:crates/jrsonnet-evaluator/src/ctx.rs`). Поиск переменной — по `IStr` с подъёмом по `branch_point`.
- Вехи структуры кода evaluate до LIR:
  - `8dc1868a` 2020-06-28 `refactor(evaluator): extract Apply evaluation`; `dcbb7615` 2020-07-01 `extract obj value evaluation`.
  - `f38d2641` 2021-07-04 `refactor: split evaluation code` — `evaluate.rs => evaluate/mod.rs` + новый `evaluate/operator.rs`.
  - `88a0ba11` 2022-04-24 `feat: field destructuring` — новый `evaluate/destructure.rs`.
  - `d5225b82` 2026-04-05 — новый `evaluate/compspec.rs`.

### 1.2 Разделение AST/IR перед анализом (март 2026)

- `9411dba1`, `15dca76c`, `a8b25fbf` (2026-03-19) — `refactor(ir): explicit Rc wrapping / drop Parened expr / flatten obj member`.
- `44f6e2c9` 2026-03-22 `refactor: split peg parser and ir` — `crates/jrsonnet-parser` → `crates/jrsonnet-ir` (expr/function/location/source/unescape) + `crates/jrsonnet-peg-parser`.
- `a34df9df` 2026-03-23 `slop: implement ir parser` — рукописный `jrsonnet-ir-parser`.
- `39f1cf90` (PR) — `drop peg parser`; `2c4d8c36` (PR) — IR-парсер на арене (`bumpalo`), `Expr<'a>`.

### 1.3 `analyze.rs` — статический анализ и lowered IR (`LExpr`)

- **Появился:** `1979dbda` 2026-04-05 `feat: static analysis` (1668 строк + 24 snapshot-теста в `analysis_tests/`). Сообщение без тела. В этом коммите модуль ещё не используется evaluate.
- **Назначение — из `//!` модуля** (`crates/jrsonnet-evaluator/src/analyze.rs:1-15`, текст не менялся с первого коммита):
  > Static analysis of jsonnet IR. Walks the IR tree and produces a lowered IR (`LExpr`) with named locals resolved to numeric [`LocalId`] and dependency analysis markers for every expression describing which objects and locals the expression depends on
- **Подключён:** `d5225b82` 2026-04-05 `refactor(evaluator): use static analysis` (31 файл, +1716/−1398). `evaluate` начинает работать по `&LExpr`; `Context` переходит с map имён на вектор по `LocalId`:
  ```rust
  struct ContextInternal {
      sup_this: Option<SupThis>,
      /// `bindings[i]` corresponds to `LocalId(offset + i)`.
      bindings: Vec<Option<Thunk<Val>>>,
      offset: u32,
      parent: Option<Context>,
  }
  ```
  Подготовительные коммиты того же дня: `0f5b614a` (`drop FuncVal::Thunk`), `150f2864` (`always use prepared calls`), `a486673b` (`unified ContextBuilder`, удалён `map.rs` с `LayeredHashMap`), `e9c741d7`, `d6e3ee65`, `f3c8ed70` (`do not expose direct operator evaluator access`).
- **Явные captures/locals:** `cf33b6ed` 2026-05-03 `feat(analyze): explicit captures/locals`, тело коммита: **«Inspired by GHC closures»**. Появляются `ClosureShape`, `LSlot::{Local, Capture}`, `LocalSlot`, `CaptureSlot`.
- **«Closure interpreter»:** `be410fc5` 2026-05-03 `refactor: closure interpreter` — `ContextInternal { captures: Cc<Vec<Thunk<Val>>>, locals: Cc<LocalsFrame>, sup_this }`, `LocalsFrame::{Once1, Once, Iter}`, `PackedContext`, `IterContext`; `ContextBuilder` и `Pending`-контексты уходят.
- Дальнейшие правки анализа: `40875769` (better error display), `b89fdd32` 2026-05-08 `split literals and trivials`, `d0b9ff27` 2026-05-08 `refactor: trivial arrays` (`LExpr::ArrConst`), `79bb3812`/`da472725`/`cdbcd9fd` 2026-05-14 (hoisting/loop-invariant compspec), `e5405241` 2026-05-21 `docs: loop_invariant context note`, `a62fc6b0` 2026-10-07.
- **`TrivialVal`:** как тип IR появился в `b89fdd32` (2026-05-08, `jrsonnet-ir`). Собственный `analyze::TrivialVal` (с `IStr`, `#[derive(Leaf)]`) — в `2c4d8c36` (PR), с `impl From<jrsonnet_ir::TrivialVal<'_>>`, потому что IR стал арена-заимствованным. На HEAD — `analyze.rs:151`, не в `lir.rs`.
- **`arridx`:** `pub(crate) fn arridx(i: usize) -> u32` живёт в `arr/mod.rs:295` (не в `lir.rs`); doc: «Checks that the usize does not exceed 4g with debug assertions enabled» (`arr/mod.rs:292-293`). Появился в `b8427047` 2026-05-07 `style: fix clippy warnings`, расширен в `d0b9ff27`.

### 1.4 `lir.rs` — `Code` / `ExprId` / `Lir`

- **Появился:** `2feb6eaf` (PR, 297 строк). До этого `LExpr` был деревом на `Box<LExpr>`/`Rc<LExpr>`.
- Переход на индексы виден в `2c4d8c36` (`analyze.rs`): `Box<LExpr>` → `ExprId`, `Rc<Vec<LExpr>>` → `Box<[ExprId]>`, `Rc<LFunction>` → `Box<LFunction>`, `body: Rc<LExpr>` → `body: ExprId`.
- На HEAD (`lir.rs`): `ExprId(NonZeroU32)` (:15), `Spanned<T>` (:24), `#[derive(Leaf)] #[leaf(non_moving)] pub struct Code { source, exprs: Box<[LExpr]> }` (:53-58), `CodeBuilder` (:94), `Lir<'s, T = LExpr> = Proj<'s, Code, T>` (:162), `HeapLir` (:163), `LirExt` (:165), макрос `project_variant!`.
- **[вывод]** `Code` — один неперемещаемый GC-leaf на файл; `Lir` — пара «rooted-указатель на `Code` + `&T` внутрь него», чтобы ссылки на куски LIR можно было хранить в GC-куче (в thunk'ах/функциях) без `Rc`. Комментариев в `lir.rs` нет (0 doc-строк) — объяснения автора **[нет в истории]**.
- `dee6e006`: рукописные `Lir`/`HeapLir` (с ручными `unsafe impl Trace/Rootable/RootClone/IntoHeap`, −146 строк) заменены на обобщённые `jrsonnet_gc::{Proj, HeapProj}`.

### 1.5 `function/prepared.rs` — prepared calls

- **Появился:** `b915f23c` 2026-03-19 `refactor: prepared signatures in IR` (165 строк; одновременно `jrsonnet-parser/src/function.rs` с `FunctionSignature`). Изначально: `PreparedCall { named: Vec<(usize, usize)>, defaults: Vec<usize> }` + `prepare_call(params, unnamed, named)`.
- Развитие: `0111266c` 2026-03-21 `perf: use prepared call for KeyF`; `c0a2148b`/`57e587bf`/`795a53dd` 2026-03-22 (`use PreparedFunction for NativeFn`, `drop ArgsLike abstraction` — удалён `function/arglike.rs`); `150f2864` 2026-04-05 `always use prepared calls` (из `function/parse.rs` −208 строк); `5fc1275a`; `704dc29e` 2026-05-03 `drop default args parser` (удалён `function/parse.rs`).
- **Предшественники, не влитые как есть:**
  - `origin/refactor/preparsed-calls`: `ed0455a4` 2024-11-24 `refactor: in-progress preparsed calls` (36 файлов; merge-base `a31a8ef0`). В HEAD не входит.
  - `origin/feat/saner-memory-layout`: `9cae2c50` 2025-05-10 `feat: prepared calls`. В HEAD не входит.
- Мотивация в сообщениях не описана **[нет в истории]**; по диффу — разбор именованных/дефолтных аргументов один раз на callsite вместо каждого вызова. На HEAD остались `FIXME: bitmask` (`prepared.rs:98`) и `FIXME: O(n) for arg existence check` (`:102`).

### 1.6 `arr/spec.rs`

- **Появился:** `62ffdd8c` 2022-12-03 `refactor: more array specializations` — `ArrValue` вынесен из `val.rs` (−371 строк) в `arr/mod.rs` (enum) + `arr/spec.rs` (trait `ArrayLike` и специализации).
- Предыстория: `028057c8` 2020-12-01 (`ArrValue` enum в `val.rs`), `69d179bf` 2022-04-20 `perf: O(1) std.reverse, std.range`, `4c008687` `perf: lazy slice`.
- `23d571a0` 2023-08-06 `refactor: move arrays to use dyn ArrayLike` — `pub struct ArrValue(Cc<TraceBox<dyn ArrayLike>>)`.
- `4944c9eb` 2026-04-04 `drop CharArray` (на HEAD `CharArray` снова есть, `arr/spec.rs:146`), `d0b9ff27` trivial arrays, `2feb6eaf` — переписан под новый GC (`HeapArr(Member<dyn ArrayLike>)`, `EagerArray(GcSlice<HeapVal>)`, `LazyArray(GcSlice<HeapThunk>)`).

### 1.7 `obj/static_shape.rs`

- **Появился:** `7bd5bbd0` 2026-05-08 `perf: static object shapes` (213 строк; +86 в `analyze.rs`, +87 в `evaluate/mod.rs`). `ObjShape { fields: Vec<ShapeField> }`, `StaticShapeOopObject { shape: Rc<ObjShape>, bindings: TraceBox<[MaybeUnbound]>, assertion }`.
- **[вывод]** анализатор заранее вычисляет набор полей объектного литерала со статическими именами; рантайм-объект хранит только массив значений, а имена/флаги — общий `ObjShape`. Тела у коммита нет.
- Предпосылки в obj: `8a6eedd4` 2023-08-10 `refactor: dyn ObjValue` (`ObjectLike`, `OopObject`); `faca88a4` 2026-02-08 `refactor: greately simplify object self/super implementation` (тело: `Fixes: …/issues/195`); `ac5b435d` 2026-03-21 `split OopObject into different file` (`obj.rs => obj/mod.rs` + `obj/oop.rs`); `a102a18f` 2026-04-26 `refactor: drop im-rc` (тело: «Not worth it. It gives some improvements in some benchmarks, but at the cost of much complex memory layout, I do not consider that a win»); `8f97cd5c` `move entry ids to oop object`.

### 1.8 `owned.rs`

- **Появился:** `2feb6eaf` (773 строки). Содержит публичные «владеющие» типы без лайфтайма скоупа: `pub enum Val` (:24), `Arr(Global<dyn ArrayLike>)` (:38), `Obj(Global<ObjValueInner>)` (:41), `Func(FuncInner)` (:44, варианты `Normal(Global<FuncDesc>) | Static(&'static &'static dyn Builtin) | Builtin(Global<dyn Builtin>)`), `ObjBuilder`, `MemberBuilder`, `apply_tla`.
- **[вывод]** прежний `Val` (GC-значение на `Cc`) расщеплён на три: `HeapVal` (в куче, `Member`), `LocalVal<'s>` (rooted в `Scope`), `owned::Val` (держится `Global`-корнями, для внешнего API). Имя `Val` сохранено за owned-вариантом, поэтому `jrsonnet_evaluator::Val` у внешних пользователей остался, но это другой тип. Комментариев в `owned.rs` нет (0 doc-строк).

### 1.9 `ctx.rs` — `HeapContext`, слоты

- Файл существует с `1e470a76` 2020-06-27 (переименование крейтов); сам `Context` — с `067b138a`.
- Эволюция представления: `Rc<ContextInternals>` (2020) → `Gc<…>` (`ab385dd4` 2021-06-05) → `Cc<…>` (`a7408d3b` 2021-11-27) → `ContextBuilder` (`21a51316` 2022-07-24) → state внутри контекста (`30d381be` 2022-10-26 `move state to context`) → обратно в глобал (`1c69f1ac` 2026-02-08 `move state to global`) → `Vec` по `LocalId` (`d5225b82`) → captures + `LocalsFrame` (`be410fc5`) → `HeapContext(Member<ContextInternal>)`, `ContextInternal = InlineSlots<ContextHead, HeapThunk>` (`2feb6eaf`; HEAD `ctx.rs:21,49`).
- `dee6e006`: построение контекстов через `Builder`/`Fresh`/`fresh!` (`Scope::build_slots`).
- `c6e9954a`: в `ContextHead` добавлено `escaped: Cell<bool>` и хук `#[gc(unsafe_on_unroot = mark_escaped)]` на `HeapContext` (`ctx.rs:20-31`), `Context::escaped()`/`replace_local()`; используется в `evaluate/compspec.rs` для переиспользования одного фрейма между итерациями eager-comprehension, пока контекст не «утёк» в кучу. (Аналог до GC — `IterFrame.captured: Cell<bool>` + `Cc::is_unique` в `be410fc5`.)
- Контракт анализатор↔рантайм зафиксирован в doc (`ctx.rs:214-220`): «The analyzer guarantees that slot indices are in range and that letrec setup completes before the first read. A panic indicates an analyzer/runtime invariant violation, not a user error.»

### 1.10 TCO / трамплин / VM

- **`origin/feature/proper-tco`** (merge-base `777cdf53`, 3 коммита впереди, в HEAD не входят):
  - `52cd99e2` 2023-06-18 `perf: proper TCO optimization` — `evaluate` переписан в цикл над `Fifo<TailCallApply>` с макросами `tco!`/`tco_queue!`/`tco_become!` (в диффе комментарий «Until before statement is not stable»), +588/−223 в `evaluate/mod.rs`.
  - `2eb67544` 2023-07-09 `refactor: flatten tco execution` — `struct TcVM { apply: Fifo<TailCallApply>, … }`, `evaluate_inner`, proc-макросы `tco`/`tcr`/`tcok` в `jrsonnet-macros`.
  - В диффе остались `// FIXME: short-circuiting binary op`, `// TODO: Proper TCO optimization for builtins`, `// TODO: preserve`, закомментированный код.
  - **Почему не влито — [нет в истории]:** тел у коммитов нет, ветка просто остановилась 2023-07-09; ни в master, ни в документации причин не записано. Домысливать не буду.
- **В основной линии:** `3c251da0` 2026-05-07 `feat: minimal tco` — `evaluate` обёрнут в `loop { … continue }`; хвостовые позиции `LocalExpr`, `IfElse` (then/else), `AssertExpr` (rest) переприсваивают `ctx`/`expr` вместо рекурсии. `Apply` остаётся рекурсивным вызовом. На HEAD это `evaluate/mod.rs:208-262`.
- Глубина рекурсии решается иначе: `ensure_sufficient_stack` + `stacker::grow` (`evaluate/mod.rs:37-69`), `stack.rs` (`284612bf` 2022-10-25 `refactor!: implement stack size limit using thread local`), `a9ea23ac` 2026-06-04 `ci: benchmark stack size`.
- `tailstrict`: `8eff8514`/`432b1721`/`d52916af` (2020-06), `685a983a` 2023-04-08.
- Отдельной VM/байткода в истории основной ветки нет. Слова `trampoline`/`bytecode` в сообщениях коммитов (все ветки) не встречаются.

---

## 2. Evaluator: где жили типы и кто куда переезжал

Таблица получена `git grep` по определениям на контрольных коммитах.

| Тип | 2020-05 `067b138a` | 2020-06 `1e470a76` | 2021-07 `f38d2641` | 2022-04 `c137fa77` | 2022-12 `62ffdd8c` | 2023-08 `8a6eedd4` | 2026-03 `ac5b435d` | до PR `6ba72b91` | HEAD |
|---|---|---|---|---|---|---|---|---|---|
| `Val` | val.rs | val.rs | val.rs | val.rs | val.rs | val.rs | val.rs | val.rs:451 | `HeapVal` val.rs:465, `LocalVal<'s>` val.rs:495, owned `Val` owned.rs:24 |
| `FuncDesc` | val.rs | val.rs | val.rs | **function/mod.rs** | function/mod.rs | = | = | function/mod.rs:50 | function/mod.rs:51 |
| `FuncVal` | — | — | val.rs (с `a5391ab8` 2020-08-24) | **function/mod.rs** | = | = | = | function/mod.rs:123 | `HeapFunc` function/mod.rs:146 (rooted `LocalFunc`); owned `Func` owned.rs:44 |
| `LazyVal`/`Thunk` | trait `LazyVal` val.rs | struct `LazyVal` val.rs | val.rs | `LazyVal` val.rs | `Thunk<T>` + `ThunkValue` val.rs (переименован в `88a0ba11` 2022-04-24) | = | = | val.rs | `HeapThunk` val.rs:91 (rooted `Thunk<'s>`), `ThunkValue` val.rs:26 |
| `ObjValue` | obj.rs | obj.rs | obj.rs | obj.rs | obj.rs | obj.rs (`dyn ObjectLike`, `OopObject`) | **obj/mod.rs** + obj/oop.rs | obj/mod.rs:297 | `HeapObj` obj/mod.rs:399 (rooted `LocalObj`), `ObjValueInner` :339; owned `Obj` owned.rs:41 |
| `ArrValue` | — | — | val.rs (с `028057c8` 2020-12-01) | val.rs | **arr/mod.rs** (enum) + arr/spec.rs | struct над `dyn ArrayLike` (`23d571a0`) | arr/mod.rs | arr/mod.rs | `HeapArr` arr/mod.rs:17 (rooted `LocalArr`); owned `Arr` owned.rs:38 |
| `EvaluationState`/`State` | — | lib.rs `EvaluationState(Rc<…>)` | lib.rs | lib.rs `State(Rc<…>)` (переименован в `cb29d297`) | lib.rs `State(Cc<…>)` | = | = | lib.rs:244 `State(Cc<…>)` | lib.rs:220 `State(Rc<…>)` |
| `EvaluationStateInternals` | — | lib.rs | lib.rs | lib.rs | lib.rs | lib.rs | lib.rs | lib.rs:232 | lib.rs:208 |
| `FileData` | — | lib.rs (tuple struct) | lib.rs | lib.rs | lib.rs | lib.rs | lib.rs | lib.rs:193 | lib.rs:170 |
| `Context` | ctx.rs | ctx.rs | ctx.rs | ctx.rs | ctx.rs | ctx.rs | ctx.rs | ctx.rs:20 | `HeapContext` ctx.rs:21 (rooted `Context<'s>`) |
| `LazyBinding`→`MaybeUnbound`, `Bindable`→`Unbound` | — | lib.rs | lib.rs | lib.rs | lib.rs (переименованы до `30d381be`) | lib.rs | lib.rs | lib.rs:68,78 | **obj/mod.rs:136,147** (`HeapMaybeUnbound`) |
| `ManifestFormat` | — | — | val.rs (enum) | val.rs | **manifest.rs** (trait) | = | = | manifest.rs | manifest.rs:10 |
| `IndexableVal` | — | — | — | val.rs (`0b0d703c` 2021-07-05) | val.rs | val.rs | val.rs | val.rs | val.rs:207 |
| `StrValue` | — | — | — | — | val.rs (`2afd5ff0` 2022-12-03) | val.rs | val.rs | val.rs | `HeapStrValue` val.rs:295 |

**Итог по сути:** `State`/`EvaluationStateInternals`/`FileData` никогда не покидали `lib.rs`. `Val` никогда не покидал `val.rs` до `2feb6eaf`. `Context` никогда не покидал `ctx.rs`. Реальных переездов между модулями четыре: `FuncVal/FuncDesc` (val.rs → function/), `ArrValue` (val.rs → arr/), `ObjValue` (obj.rs → obj/{mod,oop}.rs), `Unbound/MaybeUnbound` (lib.rs → obj/mod.rs).

### 2.1 Коммиты, явно создававшие/разрывавшие зависимости между модулями

Перенос/расщепление файлов:
- `78fff5c6` 2020-07-17 `refactor: extract standard library to another module` — из `lib.rs` в `builtin/{mod,stdlib}.rs`.
- `be66091d` 2020-07-19 `refactor: merge trace to evaluator` — крейт `jrsonnet-trace` → `evaluator/src/trace/mod.rs`.
- `d4459387` 2020-08-15 `refactor(evaluator): extract json to module` — манифест из `val.rs` (−148) в `builtin/manifest.rs`.
- `a5391ab8` 2020-08-24 `perf: unify function calls` — появляется `FuncVal` в `val.rs`; из `evaluate.rs` −424, в `builtin/mod.rs` +349.
- `f38d2641` 2021-07-04 `refactor: split evaluation code` — `evaluate.rs` → `evaluate/{mod,operator}.rs`.
- `f047fb13` 2021-07-04 `refactor: object builder` — `ObjValueBuilder` в `obj.rs`.
- **`c137fa77` 2022-04-24 `refactor: move modules from root`** — главный «переезд»: `function.rs` (−549) → `function/{mod,arglike,parse,native}.rs`; `native.rs => function/builtin.rs`; `builtin/* => stdlib/*`; **`FuncDesc`/`FuncVal` из `val.rs` (−107) в `function/mod.rs`**.
- `ab6ba993` 2022-07-24 `refactor(evaluator)!: remove standard library` — тело: «Implementation will be moved to jrsonnet-stdlib crate / BREAKING CHANGE: `State::with_stdlib` was removed». Разрыв evaluator ↔ stdlib (обратная зависимость через `ContextInitializer`).
- `aa97bc0e` 2022-08-07 `test: update for split stdlib`.
- `7b8b823d` 2022-10-25 `refactor!: implement serde support directly` — «Instead of relying on `serde_json::Value`».
- `284612bf` 2022-10-25 `refactor!: implement stack size limit using thread local` — новый `stack.rs`, из `lib.rs` −176.
- `5f620e2b` 2022-11-10 `refactor: remove tla from state` — новый `tla.rs`.
- `78be6165` 2022-11-10 `refactor: remove ManifestFormat from state` — формат манифеста из `val.rs` (−220) в `stdlib/manifest.rs`; `06bf1b38` `remove trace format from state`.
- `9a505513` 2022-11-12 `refactor: move yaml implementation to stdlib` — здесь же появился корневой `manifest.rs`.
- **`62ffdd8c` 2022-12-03 `refactor: more array specializations`** — `ArrValue` из `val.rs` (−371) в `arr/{mod,spec}.rs`.
- `2afd5ff0` 2022-12-03 `refactor: extended strings` — `StrValue`.
- `23d571a0` 2023-08-06 `refactor: move arrays to use dyn ArrayLike`; `8a6eedd4` 2023-08-10 `refactor: dyn ObjValue`.
- `7b38a7f3` 2024-05-28 `refactor: move push_frame out of State struct`; `afca77d1` 2024-05-19 `refactor: drop interior mutable settings from State`.
- `772afa00` 2026-02-08 `refactor: saner imports from TLA/std.extVars`; `1c69f1ac` 2026-02-08 `refactor: move state to global`.
- `fc45c6ca` 2026-02-12 `refactor: turn Thunk structure around to reduce allocations`.
- **`ac5b435d` 2026-03-21 `refactor: split OopObject into different file`** — `obj.rs => obj/mod.rs` + `obj/oop.rs`.
- `44f6e2c9` 2026-03-22 `refactor: split peg parser and ir`; `bd50dd19`/`f0c8338d` 2026-03-22 `split Typed into FromUntyped and IntoUntyped`, `split TypedObj derives`; `795a53dd` `drop ArgsLike abstraction`.
- `a486673b` 2026-04-05 `refactor: unified ContextBuilder` — удалён `map.rs`.
- `f3c8ed70` 2026-04-05 `refactor: do not expose direct operator evaluator access`.
- `d5225b82` 2026-04-05 — evaluate/ctx/function начинают зависеть от `analyze`.
- `3132268a` 2026-07-31 `refactor: remove asserting object list from thread-local`.
- **`2feb6eaf`** — удалён `dynamic.rs` (`Pending`), удалён крейт `jrsonnet-interner` (`IStr`/`IBytes` теперь из `jrsonnet_gc`), `Unbound`/`MaybeUnbound` из `lib.rs` в `obj/mod.rs`, добавлены `lir.rs`, `owned.rs`; у `State` методы раздвоились на `*_in<'s>(&self, s: &mut Scope<'s>, …) -> Result<LocalVal<'s>>` и owned-обёртки.

Смены глобального состояния (важно для зависимостей «всё → State»):
- `1450eba5`/`b855963d`/`fab41c8d` 2020-06 — `EvaluationState` и thread-local;
- `cb29d297` 2022-04-21 `refactor: remove implicit global state` — `State` передаётся явно (переименован из `EvaluationState`);
- `30d381be` 2022-10-26 `refactor: move state to context`;
- `1c69f1ac` 2026-02-08 `refactor: move state to global` — снова глобал (`with_state`, HEAD `lib.rs:241`).

Смены GC, каждая переписывала почти все модули evaluator:
- `ab385dd4` 2021-06-05 `feat(jrsonnet-evaluator): implement gc` — `gc = "0.4.1"` (rust-gc); тело: «Some manual Trace/Finalize implementations can be replaced with derives with https://github.com/Manishearth/rust-gc/pull/116 getting merged».
- `a9d1e037` 2021-07-04 `refactor: switch to jrsonnet-gc` — внешний крейт `jrsonnet-gc = "0.4.2"` (форк rust-gc; **не** нынешний `crates/jrsonnet-gc`).
- `a7408d3b` 2021-11-27 `refactor: switch gc to gcmodule` — `gcmodule` (форк `CertainLach/gcmodule`, ветка `jrsonnet`), появился `evaluator/src/gc.rs`; `bde2637f` 2022-06-05 `switch to released gcmodule fork`; `eccec919` 2023-01-23.
- `2feb6eaf` — на `crates/jrsonnet-gc`.

---

## 3. GC

### 3.1 Попытки до `crates/jrsonnet-gc`

| Ветка | Состояние | Что там |
|---|---|---|
| `origin/gc` | merge-base `7e00c7d8`, +6 | 2020-10-20: `make ContextCreator/LazyVal/LazyBinding lambda-free` (подготовка к трассировке) |
| `origin/rust-gc` | merge-base `7e00c7d8`, +8 | те же + `c1ac48a8` 2020-10-20 `feat: implement garbage collection using rust-gc` |
| `origin/gcmodule` | +0 (полностью в HEAD) | влито; см. `a7408d3b`, merge `2d3e9127` 2022-01-04, `74199ce7` 2022-04-20 |
| `origin/feature/try-boa-gc` | merge-base `eeb6fd05`, +1 | `7fd85a52` 2024-01-16 `feat: try to use boa gc` (`jrsonnet-gcmodule` → `boa_gc` git 0.17.0; 39 файлов). Не влито, причин нет |
| `origin/feat/saner-memory-layout` | merge-base `6baa18de`, +42 | 2024-11…2025-05: `cc_dyn` для `Thunk`/`ArrValue`/`ObjLayer`, `move TraceBox to jrsonnet-gcmodule`, `owned context value`, `prepared calls`, `eager iteration`, `greately simplify object self/super`, `move global state to thread-local`, `saner imports from TLA/std.extVars`. Ветка как есть не влита; коммиты с теми же subject появились в master с датами 2026-02…03 (`772afa00`, `1c69f1ac`, `faca88a4`, `bd50dd19`) — **[вывод]** перенесены вручную/cherry-pick |

Причины отказа от rust-gc/boa-gc/gcmodule в сообщениях не записаны **[нет в истории]**.

### 3.2 Когда появился каждый файл `crates/jrsonnet-gc/src`

Весь крейт появляется в `6d019310` (2026-10-13, `feat: new gc`, 141 файл, +11228) одним коммитом; предыстории разработки (отдельных шагов) в репозитории нет.

| Файл | Добавлен | `2feb6eaf` | `dee6e006` | `c6e9954a` | HEAD строк |
|---|---|---|---|---|---|
| `backend/mod.rs` | `6d019310` (51) | — | +3 (doc к `BACKEND`) | — | 54 |
| `backend/blocks.rs` | `6d019310` (298) | — | — | — | 298 |
| `backend/marksweep.rs` | `6d019310` (882) | — | — | — | 882 |
| `backend/mmtk/{mod,active_plan,collection,object_model,reference_glue,scanning,slice,trigger}.rs` | `6d019310` | — | — | — | 870 всего |
| `barrier.rs` | `6d019310` (67) | — | — | — | 67 |
| `buffer.rs` | `6d019310` (90) | — | ±56 | — | 126 |
| `cells.rs` | `6d019310` (387) | — | ±196 | — | 503 |
| `gcbox.rs` | `6d019310` (266) | — | +54 | — | 320 |
| `global.rs` | `6d019310` (138) | — | +29 | +8 | 175 |
| `heap.rs` | `6d019310` (458) | — | ±119 | +20 | 553 |
| `istr.rs` | `6d019310` (517) | — | ±53 | +310 | 864 |
| `lib.rs` | `6d019310` (63) | ±5 | +115 | ±4 | 173 |
| `map.rs` | `6d019310` (254) | — | ±195 | +22 | 445 |
| `member.rs` | `6d019310` (128) | — | +26 | +14 | 168 |
| `root.rs` | `6d019310` (404) | — | +36 | — | 440 |
| `scope.rs` | `6d019310` (357) | — | +169 | — | 516 |
| `slots.rs` | `6d019310` (220) | — | +33 | +19 | 272 |
| `thread.rs` | `6d019310` (223) | — | +76 | — | 299 |
| `trace.rs` | `6d019310` (526) | — | +109 | — | 633 |
| `build.rs` | **`dee6e006`** (111) | | | — | 111 |
| `proj.rs` | **`dee6e006`** (142) | | | — | 142 |
| `slice.rs` | **`dee6e006`** (146) | | | — | 146 |

**Переносов файлов между модулями внутри `jrsonnet-gc` не было** (`git show -M` не показывает rename; все три «новых» файла — чистые добавления). Перенос был **между крейтами**: `Lir`/`HeapLir` из `evaluator/src/lir.rs` обобщены в `gc/src/proj.rs` (`dee6e006`); `IStr`/`IBytes` из удалённого `crates/jrsonnet-interner` (с `695a2f8d` 2021-01-06 `feat: string interning`) — в `gc/src/istr.rs` (в `6d019310` interner уже зависел от `jrsonnet-gc`, в `2feb6eaf` удалён).

### 3.3 Что внёс каждый из трёх коммитов

**`2feb6eaf` `refactor: move jrsonnet to new gc`** (115 файлов, +8940/−5923)
- В `jrsonnet-gc`: почти ничего — `lib.rs` ±5, тесты, `gc-derive` ±36; ui-тест `heap_prefix_rooted_mismatch` перенесён из `tests/ui` в `tests/ui-pass/heap_prefix_rooted_override.rs`.
- Основное — evaluator: все модули переписаны с `Cc<…>` на пары `Heap*`/rooted + `&mut Scope<'s>` первым аргументом; добавлены `lir.rs`, `owned.rs`, `tests/gc_smoke.rs`; удалены `dynamic.rs`, `crates/jrsonnet-interner`; `State(Cc<…>)` → `State(Rc<…>)`; фичи `mmtk`, `gc-stress`, `gc-move-stress` прокинуты в evaluator.
- Затронуты также stdlib, cli, bindings/jsonnet, bindings/jrsonnet-web, tests.

**`dee6e006` `feat: projections`** (88 файлов, +3955/−1134)
- Новые модули: `proj.rs` (`Proj<'s, O, T>`: rooted-владелец + ссылка внутрь него; `HeapProj<O, T>`; `project`/`try_project`/`iter`), `slice.rs` (`GcSlice<T>` — неизменяемый срез в куче, rooted-форма `Vec<T::Rooted>`), `build.rs` (`Builder<'w,'s>`, `Fresh<'w, T>` с брендом-лайфтаймом, макрос `fresh!`; `Scope::build`/`build_dyn`/`build_slots`).
- Переименования: `GcVec` → `GcCellVec`; `GcMap` → `GcCellMap`, а `GcMap` стал новым неизменяемым типом.
- `trace.rs`: `GcFree` (sealed) и макрос `gc_free_dyn!`.
- `buffer.rs`: `GcAlloc` реализует и `std::alloc::Allocator`, и `allocator_api2::alloc::Allocator`.
- `lib.rs`: добавлен весь `//!`-обзор (78 строк) и doc к `scope!`. Большая часть `///`-документации крейта появилась именно здесь.
- Новые compile-fail тесты: `build_cross_brand`, `build_escape_outer`, `build_escape_thread_local`, `copy_member`, `gc_free_dyn_without_supertrait`, `gc_free_impl_holds_member`, `proj_foreign_ref`, `proj_moving_owner`.
- Evaluator: `lir.rs` −146 (переход на `Proj`), `ctx.rs` ±165.
- Фича `num-bigint` в `jrsonnet-gc`.

**`c6e9954a` `feat: escape analysis`** (24 файла, +1005/−54)
- `gc-derive`: атрибут `#[gc(unsafe_on_unroot = path)]`; doc: «call `path(&rooted)` every time a rooted value of the type is converted to the heap form, i.e. is about to be stored in the heap. … The function is called in the middle of a heap write: it should not allocate in the heap, run the garbage collection, or enter a scope.»
- `istr.rs` +310: «loose» (неинтернированные) строки — `LStr`/`HeapLStr`, флаги `LOOSE`/`FORWARD`, `StrPool::{alloc_loose, lookup, promote}`, `lookup_str`; в `heap.rs` соответствующие `alloc_loose`/`promote`/`lookup`.
- `slots.rs`: `unsafe fn InlineSlots::replace`; `member.rs`: `unsafe fn get_unscoped`; `map.rs`: `insert_unique`; `global.rs`: `try_root`.
- Evaluator: `ContextHead.escaped` + `mark_escaped`, переиспользование фрейма в `evaluate_compspecs_eager`; `StrValue::Loose` / `HeapVal::StrLoose`; `#[repr(usize)]` на `LocalVal` с комментарием про store-to-load forwarding (`val.rs:492-494`).
- **[вывод]** «escape analysis» здесь динамический (флаг, выставляемый при unroot), а не статический проход в `analyze.rs` — `analyze.rs` этим коммитом не тронут.

### 3.4 Два бэкенда и выбор

- Выбор — compile-time, `crates/jrsonnet-gc/src/backend/mod.rs:9-22`:
  ```rust
  #[cfg(not(feature = "mmtk"))] pub(crate) use marksweep::MarkSweep as Backend;
  #[cfg(feature = "mmtk")]      pub(crate) use mmtk::MmtkBackend as Backend;
  #[cfg(all(feature = "mmtk", any(windows, target_family = "wasm")))]
  compile_error!("the mmtk backend is only supported on linux and macos");
  ```
  Тип `Backend` один на сборку; динамической диспетчеризации нет. `pub const BACKEND: &str` = `"marksweep"` | `"mmtk-sticky-immix"` (`backend/mod.rs:27`).
- Фича прокинута: `jrsonnet-gc/mmtk` ← `jrsonnet-evaluator/mmtk` (`evaluator/Cargo.toml:45-46`, комментарий «MMTk garbage collector backend (linux/macos only)») ← `cmds/jrsonnet`, `bindings/jsonnet`, `tests`. Зависимость: `mmtk = "=0.33.0"`, `features = ["object_pinning"]`.
- Единственное текстовое описание — `lib.rs:70-77`: «The default backend is a built-in generational mark-sweep collector. The `mmtk` feature switches to MMTk sticky immix…».
- Различия, видимые в коде: `Config.nursery`/`poison_freed` — «Only used by the mark-sweep backend»; `Config.threads`/`max_heap` — «Only used by the mmtk backend» (`heap.rs:33-62`); `HeapError::ProcessBusy` — «the mmtk backend only supports one at a time» (`heap.rs:88-89`); тесты под mmtk сериализуются мьютексом (`tests/cases.rs:14`).
- **Зачем два бэкенда — [нет в истории].** Ни в коммитах, ни в комментариях обоснования нет. Из фактов: mmtk не собирается под windows/wasm, а в workspace есть `bindings/jrsonnet-web` (wasm) — значит встроенный marksweep обязателен как минимум для этих целей; бенчмарк `benches/interp.rs` сравнивает `bench_cc` (gcmodule, dev-dependency) с `gc_{BACKEND}`.

### 3.5 `BackendOps`, `GENERATIONAL`, `epoch`, `RememberedCell`

- **Документации нет.** В `barrier.rs`, `backend/mod.rs` (кроме 3 строк про `BACKEND`), `backend/marksweep.rs`, `backend/blocks.rs`, всём `backend/mmtk/*`, `buffer.rs`, `build.rs`, `proj.rs`, `slice.rs` — 0 doc- и 0 обычных комментариев. В коммитах — тоже ничего.
- В `lib.rs:79-85` стоит `#![allow(clippy::missing_safety_doc, clippy::undocumented_unsafe_blocks, …, reason = "spike: soundness argument lives in the design write-up")]`. **Этого «design write-up» в репозитории нет** (поиск по `write-up|DESIGN` в crates/xtask/docs даёт только эту строку).
- Что видно из кода (**[вывод]**):
  - `trait BackendOps: Sized` (`backend/mod.rs:33-54`): обязательные `new`, `bind`, `should_collect`, `alloc(layout, movable)`, `post_alloc`, `collect(heap, full) -> u64`, `reclaim`, `teardown`, `fill_stats`; с дефолтами — `GENERATIONAL = false`, `epoch() -> 0`, `remember`, `enter_thread`, `note_alloc`, `alloc_nogc`, `free_buffer`.
  - Оба бэкенда ставят `GENERATIONAL = true` (`marksweep.rs:97`, `mmtk/mod.rs:147`); дефолт `false` на HEAD никем не используется.
  - `epoch()` — статическая функция: marksweep читает thread-local `EPOCH` (`marksweep.rs:18-20,100-102`), увеличивает в `bind` и после каждого `collect` (`:152,224`); mmtk — `GC_COUNT` (`mmtk/mod.rs:150-152`).
  - `barrier.rs`: `CellEpoch(Cell<u32>)` хранится в каждом мутабельном контейнере (`GcCell`, `GcOnceCell`, `GcCellVec`, `GcCellMap`, `InlineSlots`). При записи `record()`: если `!GENERATIONAL || !C::NEEDS_TRACE` — ничего; если эпоха ячейки == текущей — ничего; иначе обновить и вызвать `remember(RememberedCell { cell, trace })`. То есть это write barrier «один раз на ячейку за цикл GC», а `RememberedCell` — элемент remembered set (указатель + функция трассировки).
  - marksweep складывает их в `remembered: Vec<RememberedCell>` и обходит в minor-сборке (`marksweep.rs:738-752`), очищает после full; mmtk передаёт через `memory_region_copy_post` (`mmtk/mod.rs:154-161`).
  - Отдельный `str_epoch` (`heap.rs:196,485-494`) — эпоха пометки интернированных строк.

---

## 4. Rowan parser

### 4.1 Появление и хронология

- `53827998` 2022-03-29 `feat: lsp prototype` — первый коммит крейта: `binary.rs`, `event.rs`, `lex.rs`, `lib.rs`, `marker.rs`, `parser.rs`, `string_block.rs`, `token_set.rs`, `unary.rs` + `jrsonnet-lsp/`. Генерации ещё нет, виды токенов заданы вручную в `lex.rs`.
- `c678cf8e` 2022-06-17 `refactor: introduce ungrammar` — добавлены `jsonnet.ungram`, `ast.rs`, `language.rs`, `generated/{mod,nodes,syntax_kinds,tokens}.rs`, `tests.rs`, и `xtask/` (`sourcegen/{mod,ast,util}.rs`). `lex.rs` −289, `lib.rs` −137.
- `dfc47a63` 2022-06-20 `refactor: parser and grammar compatibility` — удалён `generated/tokens.rs`, добавлены `xtask/src/sourcegen/kinds.rs` и `classify.rs`.
- `5ad3c060` 2022-06-20 `refactor: use grammar to classify tokens` — `classify.rs` удалён.
- `b1b8b4cf` 2022-06-21 `refactor: deduplicate operator definitions` — `binary.rs`, `unary.rs` удалены → `precedence.rs`.
- `6beafa85` 2022-12-13 `refactor: upgrade for new master`; `cf173f6a`/`a6892a95`/`26a3b24c` 2022-12-14.
- `a7bbbb48` 2023-05-09 `feat: try to parse locals as statements, not as expressions`.
- `3248f25f` 2023-09-11 `refactor: support new jrsonnet features in rowan parser`; `9ebfdebe` `use new rowan-parser in jrsonnet-fmt`; влито в master merge-коммитом `4ebc2d76` 2023-09-22 (`Merge pull request #132 from CertainLach/lsp`).
- `5c3244a6` 2024-03-17 `ci: temporarily disable rowan tests`; `da1c5af2` 2024-03-03 `remove unused code`.
- **`93f08ca0` 2026-03-22 `refactor: split lexer from rowan parser`** — новый крейт `jrsonnet-lexer` (`lex.rs`, `string_block.rs` перенесён, `generated/syntax_kinds.rs` для лексера); sourcegen теперь генерирует три файла.
- `d34410c4` 2026-03-22 `demote ::, ::: from full tokens to multiple colon tokens`; `7c03fc40` 2026-03-23 `feat(lexer): explicit token names`; `69c08119` 2026-04-04; `0f5424fc` 2026-05-06 `feat(rowan): alternative object comp syntax`; `42f993d5` 2026-05-08; `363bd28e` 2026-05-26 `feat: bundler` (rowan-парсер начал использоваться в `jrsonnet-pack`/`jrb`).
- Последняя правка крейта — `06482670` 2026-10-10; **PR-коммиты (`39f1cf90`…`c6e9954a`) rowan-парсер не трогают.**

### 4.2 Деление файлов

| Файл | Появился | Менялось ли деление |
|---|---|---|
| `event.rs`, `marker.rs`, `parser.rs`, `token_set.rs`, `lex.rs`, `lib.rs` | `53827998` | состав стабилен; `lex.rs` ужался до 21 строки после `93f08ca0` (обёртка над `jrsonnet-lexer`) |
| `ast.rs`, `language.rs`, `tests.rs` | `c678cf8e` | не делились |
| `generated/nodes.rs`, `generated/syntax_kinds.rs`, `generated/mod.rs` | `c678cf8e` | `generated/tokens.rs` существовал 3 дня (`c678cf8e`→`dfc47a63`) |
| `precedence.rs` | `b1b8b4cf` | заменил `binary.rs` + `unary.rs` |
| `classify.rs` | `dfc47a63` | удалён в `5ad3c060` |
| `string_block.rs` | `53827998` | перенесён в `jrsonnet-lexer` в `93f08ca0` |

### 4.3 Генерация

- Запуск: `xtask` → `Opts::Sourcegen => sourcegen::generate_ungrammar()` (`xtask/src/main.rs:58`).
- `xtask/src/sourcegen/mod.rs:34-110`: `include_str!` грамматики `crates/jrsonnet-rowan-parser/jsonnet.ungram` → `ungrammar::Grammar` → `kinds::jsonnet_kinds()` (`kinds.rs:236`, ручной список токенов/литералов/ошибок) + `ast::lower()` (`ast.rs:117`) → `generate_syntax_kinds(…, lexer=false|true)` и `generate_nodes()` → `ensure_file_contents` в:
  - `crates/jrsonnet-rowan-parser/src/generated/syntax_kinds.rs`
  - `crates/jrsonnet-rowan-parser/src/generated/nodes.rs`
  - `crates/jrsonnet-lexer/src/generated/syntax_kinds.rs`
- Соглашения грамматики (`jsonnet.ungram:1-4`, `mod.rs:16-32`): токены с суффиксом `!` — «meta»; префиксы `LIT_`, `META_`, `ERROR_`; неизвестный токен без префикса автоматически становится keyword `<NAME>_KW` («implicit kw»).
- Пайплайн разбора (`lib.rs:25-43`): `lex` → фильтр trivia → `Parser` (events) → `Sink` → `SourceFile` + `Vec<LocatedSyntaxError>`.

### 4.4 Откуда структура

- **Прямых упоминаний rust-analyzer как источника в репозитории нет**: ни в сообщениях коммитов, ни в комментариях (`grep -i 'rust-analyzer|matklad'` по crate/xtask пуст; два коммита со словом rust-analyzer — `a292d3c2`, `3ce98ca2` — про dev-окружение nix).
- Косвенные признаки (**[вывод], по внешнему знанию, не по истории**): зависимости `rowan` и `ungrammar` (обе из экосистемы rust-analyzer); структура `event.rs`/`marker.rs`/`token_set.rs`/`parser.rs` + `xtask/sourcegen` с `AstSrc`/`AstNodeSrc`/`KindsSrc`/`Cardinality`/`lower`/`ensure_file_contents`; шапка сгенерированных файлов «This is a generated file, please do not edit manually. Changes can be made in codegeneration that lives in `xtask` top-level dir.» (`xtask/src/sourcegen/util.rs:85-86`); doc у `AstNode` «The main trait to go from untyped `SyntaxNode` to a typed ast. The conversion itself has zero runtime cost…» (`ast.rs:5-9`) — эти формулировки совпадают с rust-analyzer. Атрибуции в дереве нет.

---

## 5. Документы и комментарии с архитектурными контрактами на HEAD

Документы:
- `README.adoc` (корень), `bindings/README.adoc`, `bindings/jsonnet/README.adoc`, `crates/jrsonnet-ir/README.adoc`.
- `crates/jrsonnet-evaluator/README.adoc` — две строки: «= jrsonnet-evaluator / Interpreter for parsed jsonnet tree». Устаревшие доки evaluator удалены в `3b3c1be6` 2023-02-25 `doc: remove outdated docs for evaluator`.
- `docs/`: `benchmarks.adoc`, `features.adoc`, `logowide.svg`. Архитектурного документа нет.
- `Trace` (корень) — пустой файл, 0 байт.
- У `crates/jrsonnet-gc` и `crates/jrsonnet-rowan-parser` README нет.

`//!` в трёх крейтах (исчерпывающе):
- `crates/jrsonnet-evaluator/src/lib.rs:1` — «jsonnet interpreter implementation».
- `crates/jrsonnet-evaluator/src/analyze.rs:1-15` — см. 1.3.
- `crates/jrsonnet-evaluator/src/stdlib/format.rs:1` — «faster std.format impl».
- `crates/jrsonnet-gc/src/lib.rs:1-77` — обзор GC (единственный содержательный архитектурный текст). Ключевое:
  - `:5-7` «Every thread has at most one gc heap.»
  - `:9-16` три вида указателей: `Local<'s, T>` (rooted в `Scope`, `Copy`), `Member<T>`/`OptMember<T>` (поле другого gc-объекта, не корень), `Global<T>` (персистентный корень).
  - `:18-23` «every gc type exists in two forms: the *heap* form, which holds `Member`s and lives inside of the gc heap, and the *rooted* form, which holds `Local`s and lives on the stack. The `Rootable` trait ties them together».
  - `:29-31` «The derive is applied to the heap form, and generates the rooted mirror: `Foo` for `HeapFoo`, and `FooRooted` for `Foo`.» — отсюда имена `HeapVal`/`HeapObj`/`HeapContext` в evaluator.
  - `:36-38` «Contents of `Rc`, `Arc`, `RefCell`, `Cell`, sets and map keys are not traced, thus they may only hold `NoGc` data.»
  - `:42-44` «Heap objects are immutable, except for the dedicated containers, which notify the collector about writes: `GcCell`, `GcOnceCell`, `GcCellVec`, `GcCellMap` and `InlineSlots`.»
  - `:70-77` про бэкенды и `gc-stress`/`gc-move-stress`.
- `crates/jrsonnet-rowan-parser/src/generated/{nodes,syntax_kinds}.rs:1-2` — «generated file» шапка.

Содержательные `///` в `jrsonnet-gc`:
- `scope.rs:226-240` (`Scope`): «Methods which may run the garbage collection (allocation, `collect`) take `&mut self`, methods which only read the heap take `&self`. Thus a reference borrowed from the heap using the scope (e.g. `Member::get`) can't be held across a collection.» — главный контракт, из-за которого все функции evaluator принимают `s: &mut Scope<'s>`.
- `scope.rs:24-29` (`ScopeParent`): родитель mutably-borrowed, пока жив дочерний скоуп.
- `scope.rs:435-442` (`Local`), `member.rs:9-17` (`Member`), `global.rs:73-83` (`Global`: «can't be sent to another thread»).
- `root.rs:19-32` (`Rootable`, safety-контракт согласованности `unroot`/`visit_locals`/`Trace`).
- `trace.rs:65-75` (`Trace`), `:98-107` (`NonMoving` → разрешает `Member::pinned`), `:114-120` (`NoGc`), `:151-158` (`SendDrop`: drop на потоке коллектора), `:44-49` (`DropKind`: none/deferred/send).
- `cells.rs:75-83` (`GcCell`: вложенные мутабельные контейнеры с gc-указателями — ошибка компиляции), `:299-308` (`GcCellVec`).
- `slots.rs:18-26` (`InlineSlots`: заголовок + фиксированное число write-once слотов одной аллокацией).
- `heap.rs:24-62` (`Config`), `:84-99` (`HeapError`).
- `gc-derive/src/lib.rs` — doc атрибутов `#[gc(...)]`, включая `unsafe_on_unroot`.

Содержательные комментарии в evaluator:
- `ctx.rs:214-220` — инвариант анализатор/рантайм (см. 1.9).
- `ctx.rs:241-244` — корневой контекст: «empty captures, externals filled into a fresh Once locals frame in declaration order».
- `ctx.rs:340` — «Value never uses captures, thus evaluating it against the parent gives the same result».
- `analyze.rs:96-99` (`LSlot`), `:369-374` (`LObjMembers`: когда сохранять `this`/`$`), `:456-458,468-469` (loop-invariant `over` вычисляется вне closure compspec), `:793-850` (упаковка closures/destructs), `:216-217` (`BadLocal`: частичное вычисление сломанного дерева).
- `evaluate/mod.rs:37-49` — `RED_ZONE`/`STACK_PER_RECURSION`, `ensure_sufficient_stack`.
- `evaluate/compspec.rs:166-168` — eager fast-path (комментарий устарел: говорит про «refcount stays at 1», а код уже на флаге `escaped`).
- `function/mod.rs:241-243` — `is_identity` «should only be used for optimization, not for the conditional logic».
- `val.rs:474-476` — `Num` «Should be finite, and not NaN … isn't enforced by enum».
- `val.rs:492-494` — `#[repr(usize)]` на `LocalVal`.
- `lib.rs:78-79` — `ContextInitializer`: «During import, this trait will be called to create initial context for file.»

TODO/FIXME с архитектурным смыслом:
- `analyze.rs:372` — «TODO: proper type-level validation» (связка `$`/`this`).
- `analyze.rs:1365` — «TODO: Dedicated type for object references instead of "pseudo local" BS, idk».
- `analyze.rs:933` — TODO про размер `SmallVec`.
- `function/prepared.rs:98,102` — «FIXME: bitmask», «FIXME: O(n) for arg existence check».
- `evaluate/compspec.rs:368` — «TODO: Should not be eager? CoW won't work here».
- `evaluate/mod.rs:87` — «TODO: Spanned<LFieldName>».
- `arr/mod.rs:120` — «TODO: LocalArr::Picked(inner, indexes) for large arrays».
- `typed/conversions.rs:400,430` — «TODO: View into vec using ArrayLike?», «View into BTreeMap using ObjectCore?».
- `typed/mod.rs:121` — «TODO: check_fast for fast path of union type checking».
- `evaluate/operator.rs:78` — «TODO: Support objects and arrays».
- `rowan-parser/src/parser.rs:21` — «TODO: remove all trivia before feeding to parser?»; `marker.rs:58`.
- `xtask/src/sourcegen/ast.rs:331` — «TODO: add common accessor traits here.»; `util.rs:1,31` — «FIXME: Inflector?».
- В `jrsonnet-gc/src` и `jrsonnet-gc-derive/src` TODO/FIXME/HACK нет.

---

## 6. Публичный API на HEAD и потребители

### 6.1 `jrsonnet-evaluator` (`src/lib.rs`)

Модули: `pub mod` — `async_import`, `error`, `function`, `gc`, `lir`, `manifest`, `stack`, `stdlib`, `tla`, `trace`, `typed`, `val`, `analyze`. Приватные: `arr`, `ctx`, `evaluate`, `import`, `integrations`, `obj`, `owned`.

Реэкспорты в корень:
- `pub use ctx::*` → `HeapContext`/`Context`, `ContextInternal`, `Captures`, `ContextHead`, `LocalsFrame`, `HeapPackedContext`/`PackedContext`, `HeapPackedContextSupThis`, `InitialContextBuilder`.
- `pub use obj::*` → `HeapObj`/`LocalObj`, `ObjValueInner`, `ObjHead`, `ObjectCore`, `Unbound`, `HeapMaybeUnbound`/`MaybeUnbound`, `HeapObjMember`, `ObjectAssertion`, `ObjFieldFlags`, `FieldSortKey`, `EnumFields`, `GetFor`, `FieldVisibility`, `HasFieldIncludeHidden`, `BoundField`, `CoreIdx`, `HeapSupThis`, `HeapOptSupThis`, `ObjInner`, `ObjMemberBuilder`, `ExtendBuilder`, `Visibility`, `LocalObjBuilder`, `OopObject`, `ObjShape`, `ObjShapeBuilder`, `ShapeField`, `StaticShapeOopObject`, `mod ordering`.
- `pub use import::*` → `ImportResolver`, `FileImportResolver`, `DummyImportResolver`, `AsPathLike`, `ResolvePath`, `ResolvePathOwned`.
- `pub use error::{Error, ErrorKind::*, Result, ResultExt, StackTraceElement, SyntaxError}`.
- `pub use evaluate::ensure_sufficient_stack`.
- `pub use integrations::serde::{SerializeVal, ValSeed}`.
- `pub use jrsonnet_ir::{NumValue, Source, SourceDefaultIgnoreJpath, SourcePath, SourceSpan, SourceUrl, SourceVirtual}`.
- `pub use owned::{Arr, Func, MemberBuilder, Obj, ObjBuilder, Val, apply_tla}`.
- `pub use tla::apply_tla_in`; `pub use val::{LocalVal, Thunk}`.
- `pub use jrsonnet_macros` (doc-hidden), `pub use jrsonnet_macros::Thunk`, `pub use rustc_hash`.
- Определены в `lib.rs`: `ContextInitializer`, `EvaluationStateInternals`, `State`, `StateEnterGuard`, `NestedStateGuard`, `with_state`, `in_frame`, `in_description_frame`, `InitialUnderscore`, `PreparedSnippet`, `StateBuilder`.
- `#[macro_export]`: `bail!`, `error!` (error.rs), `params!`, `names!` (function/builtin.rs), `Either!` (typed/conversions.rs), `const_tls!` (stack.rs), макрос в function/native.rs.

Публичные подмодули: `function::{CallLocation, FuncDesc, HeapFunc/LocalFunc, FoldKind, Folder, NativeFn, HeapPreparedFuncVal/PreparedFuncVal, builtin (макрос), builtin::{Builtin, StaticBuiltin, NativeCallback, NativeCallbackHandler}, jrsonnet_ir::function::*}`; `val::{HeapVal, LocalVal, HeapThunk/Thunk, ThunkValue, ThunkFn, ThunkState, MemoizedClosureThunk, ThunkRead, LoopVar, IndexableVal, HeapStrValue/StrValue, StrTree, BigIntBox, equals, primitive_equals, ArrayLike, HeapArr, LocalArr}`; `typed::{Typed, FromUntyped, IntoUntyped, Either*, BoundedUsize, …, ValType, ComplexValType, __typed_macro_prelude}`; `lir::{ExprId, Spanned, Code, Lir, HeapLir, LirExt}`; `analyze::*`; `manifest::*`; `trace::*`; `stack::*`; `tla::TlaArg`; `async_import::*`; `gc::WithCapacityExt`.

Замечание: `arr` — приватный модуль; его типы доступны только через `val::{ArrayLike, HeapArr, LocalArr}` (`val.rs:14`). `pub mod gc` в evaluator — это всего лишь `WithCapacityExt` для Fx-коллекций, не GC.

### 6.2 `jrsonnet-gc` (`src/lib.rs:87-135`)

Все модули приватные; API — только реэкспорты:
`BACKEND`; `Builder`, `Fresh` (+ hidden `__build`); `AlreadySet`, `GcCell`, `GcCellVec`, `GcOnceCell`, `GcRef`; `DynCoerce`, `DynPointee`, `DynVTable`, `GcPointee`, `RawGc` (+ hidden `__private`); `Global`; `Equivalent` (hashbrown); `Config`, `Heap`, `HeapError`, `Stats`; `HeapIBytes`, `HeapIStr`, `HeapLStr`, `IBytes`, `IStr`, `LStr`, `intern_bytes`, `intern_str`, `lookup_str`; derive `Leaf`, `Trace`; `GcCellMap`, `GcMap`; `Member`, `OptMember`; `HeapProj`, `Proj`; `RootClone`, `Rootable`, `Rooted`, `shrink`; `EscapableScope`, `EscapableStorage`, `IntoHeap`, `Local`, `ParentRef`, `Scope`, `ScopeParent`, `ScopeStorage`; `GcSlice`; `InlineSlots`; `collect`, `configure_thread`, `interop`, `leak_on_exit`, `set_default_config`, `stats`, `teardown_thread`, `try_with_scope`, `with_scope`; `DropKind`, `GcFree`, `NoGc`, `NonMoving`, `SendDrop`, `Trace`, `Visitor`. Макросы: `scope!`, `fresh!`, `gc_dyn!`, `gc_free_dyn!`, `unsafe_leaf!`.
`BackendOps`, `RememberedCell`, `CellEpoch`, `HeapInner`, `MarkSweep`, `MmtkBackend` — `pub(crate)`, наружу не видны.

### 6.3 `jrsonnet-rowan-parser` (`src/lib.rs`)

`pub use rowan`; `ast::{AstChildren, AstNode, AstToken}`; `generated::{nodes, syntax_kinds::SyntaxKind}`; `language::*` (`JsonnetLanguage`, `SyntaxNode`, `SyntaxToken`, `SyntaxElement`, `SyntaxNodeChildren`, `SyntaxElementChildren`, `PreorderWithTokens`); `parser::LocatedSyntaxError`; `token_set::SyntaxKindSet`; `pub fn parse(&str) -> (SourceFile, Vec<LocatedSyntaxError>)`. Все модули приватные.

### 6.4 Граф зависимостей workspace (по `Cargo.toml`)

- `jrsonnet-gc` ← `jrsonnet-ir`, `jrsonnet-types`, `jrsonnet-evaluator`, `jrsonnet-stdlib`, `jrsonnet-cli`, `cmds/jrsonnet-deps`, `bindings/jsonnet`, `bindings/jrsonnet-web`, `tests`. (`jrsonnet-gcmodule` остался только dev-зависимостью `jrsonnet-gc` для бенчмарка.)
- `jrsonnet-evaluator` ← `jrsonnet-stdlib`, `jrsonnet-cli`, `jrsonnet-pack`, `cmds/jrsonnet`, `cmds/jrsonnet-deps`, `bindings/jsonnet`, `bindings/jrsonnet-web`, `tests`; плюс код, генерируемый `jrsonnet-macros`.
- `jrsonnet-rowan-parser` ← `jrsonnet-formatter`, `jrsonnet-pack`, `cmds/jrb`. Evaluator от него **не зависит** (использует `jrsonnet-ir-parser`).
- `xtask` от крейтов workspace не зависит (читает `.ungram` через `include_str!`).

### 6.5 Кто чем пользуется (по `use`/путям в исходниках)

**`jrsonnet_evaluator`:**
- `jrsonnet-stdlib` — самый глубокий потребитель, работает с rooted/heap-слоем: `LocalVal`(17), `LocalObj`(9), `LocalObjBuilder`(6), `val::LocalArr`(10), `val::StrValue`(6), `Thunk`(6), `val::{HeapVal, IndexableVal, LoopVar, BigIntBox, equals, primitive_equals}`, `function::{builtin (макрос, 14), LocalFunc, NativeFn, CallLocation, FoldKind, builtin_id}`, `typed::{FromUntyped, IntoUntyped, Typed, Either*, BoundedUsize, PositiveF64, Codepoint, M1, ComplexValType, ValType, SerializeTypedObj}`, `manifest::{ManifestFormat, JsonFormat, ToStringFormat, YamlStreamFormat, escape_string_json*}`, `ContextInitializer`, `InitialContextBuilder`, `Result/ResultExt/Error/bail!/error!`, `ensure_sufficient_stack`, `in_description_frame`, `stdlib::std_format`, `tla::TlaArg`, `trace::PathResolver`, `ValSeed`, а также owned `Val`/`Obj`/`Func` (по одному разу).
- `jrsonnet-macros` (генерируемый код): `function::builtin::{Builtin, StaticBuiltin}`, `typed::__typed_macro_prelude::*`, `Thunk::memoized`, `in_description_frame`; из gc — `jrsonnet_gc::{Trace, Scope, IStr}`.
- `jrsonnet-cli`: `FileImportResolver`, `manifest::*Format`, `trace::{CompactFormat, HiDocFormat, PathResolver, TraceFormat}`, `stack::{limit_stack_depth, StackDepthLimitOverrideGuard}`, `tla::TlaArg`, `gc::WithCapacityExt`.
- `cmds/jrsonnet`: `State`, owned `Val`, `apply_tla`, `InitialUnderscore`, `SourcePath`, `SourceDefaultIgnoreJpath`, `ResultExt`, `error::{Error, ErrorKind}`.
- `cmds/jrsonnet-deps`, `jrsonnet-pack`: только `ImportResolver`/`FileImportResolver`.
- `bindings/jsonnet` (C API): только owned-слой — `Val`(5), `Arr`, `Obj`, `Func`, `State`, `apply_tla`, `ImportResolver`, `FileImportResolver`, `AsPathLike`, `ResolvePath`, `NumValue`, `function::builtin::NativeCallbackHandler`, `manifest::*`, `trace::*`, `stack::set_stack_depth_limit`, `tla::TlaArg`.
- `bindings/jrsonnet-web`: owned-слой (`Val`, `Arr`, `Obj`, `Func`, `State`, `StateBuilder`, `apply_tla`, `with_state`) + `async_import::{AsyncImportResolver, ResolvedImportResolver, async_import}`, `SourcePath`, `SourceUrl`, `NativeCallbackHandler`, `manifest::*`.
- `tests`: `State`(9), owned `Val`, `FileImportResolver`, `trace::*`, `manifest::JsonFormat`, а также rooted-слой для своих builtins — `LocalVal`, `LocalObjBuilder`, `Thunk`, `function::{builtin, LocalFunc, CallLocation, builtin::Builtin}`, `ContextInitializer`, `InitialContextBuilder`, `typed::{FromUntyped, IntoUntyped, Typed}`.

**`jrsonnet_gc`:**
- `jrsonnet-evaluator` — практически весь API (`Scope`(26), `IStr`(23), `Trace`(13), `scope!`(13), `Leaf`(12), `Local`(12), `RootClone`, `Member`, `OptMember`, `IntoHeap`, `DynCoerce`, `gc_dyn!`, `Global`, `GcCell*`, `GcSlice`, `InlineSlots`, `Builder`/`Fresh`/`fresh!`, `Proj`/`HeapProj`, `HeapIStr`/`HeapLStr`/`LStr`, `Config`, `collect`, `stats`, `configure_thread`, …).
- `jrsonnet-stdlib` — `Scope`(18), `IStr`(14), `scope!`(10), `Member`, `Local`, `Global`, `GcCellMap`, `HeapIStr`, `IBytes`, `Trace`, `Leaf`, `RootClone`, `GcFree`, `gc_free_dyn!`, `unsafe_leaf!`, `with_scope`.
- `jrsonnet-ir` — `IStr`, `IBytes`, `Leaf`, `NoGc`, `Trace`, `Visitor`; `jrsonnet-types` — `Leaf`.
- `jrsonnet-cli` — `BACKEND`, `IStr`, `collect`, `leak_on_exit`, `stats`.
- `bindings/jsonnet` — `IStr`, `unsafe_leaf!`, `interop::{ThreadHeapState, exit_thread, reenter_thread}`; `bindings/jrsonnet-web` — `IStr`, `unsafe_leaf!`.
- `tests` — `Config`, `Scope`, `collect`, `configure_thread`, `stats`, `with_scope`, `IStr`.

**`jrsonnet_rowan_parser`:**
- `jrsonnet-formatter` — `parse`, `AstNode`, `AstToken`, `SyntaxNode/Token/Element`, ~35 типов из `nodes::*`.
- `jrsonnet-pack` — `parse`, `AstNode`, `AstToken`, `LocatedSyntaxError`, `nodes::{ExprImport, ImportKindKind, Text, TextKind}`.
- `cmds/jrb` — `parse`, `AstNode`, `AstToken`, `nodes::ExprImport`.

### 6.6 Что ломает публичный API при перестановках

- **Слой owned** (`Val`, `Arr`, `Obj`, `Func`, `ObjBuilder`, `State`, `apply_tla`, `ImportResolver`, `manifest::*`, `trace::*`) — на нём стоят `bindings/*` и `cmds/jrsonnet`. Они импортируют из корня крейта, так что перенос определений между приватными модулями (`owned.rs` ↔ другие) их не ломает, пока сохраняется реэкспорт в `lib.rs:52`.
- **Слой rooted/heap** (`LocalVal`, `LocalObj`, `val::LocalArr`, `val::StrValue`, `Thunk`, `function::LocalFunc`, `typed::*`) — на нём стоят `jrsonnet-stdlib`, макросы и `tests`. Здесь пути значимы: `val::LocalArr`, `val::StrValue`, `val::HeapVal`, `val::IndexableVal`, `val::LoopVar`, `val::equals`, `function::{LocalFunc, NativeFn, CallLocation, FoldKind}`, `function::builtin::{Builtin, StaticBuiltin, NativeCallbackHandler}`, `typed::__typed_macro_prelude`. Перенос типа из `val`/`function` в другой модуль требует сохранить `pub use` по старому пути (как уже сделано для массивов в `val.rs:14`).
- Имена rooted-типов (`Context`, `LocalObj`, `Thunk`, `LocalFunc`, `PreparedFuncVal`, `PackedContext`) генерируются `#[derive(Trace)]` от `Heap*`-типа (с `#[gc(rooted = …)]`), т.е. перенос `Heap*`-определения переносит и rooted-зеркало.
- `pub use ctx::*` и `pub use obj::*` — glob-реэкспорты: любой новый `pub`-элемент в этих модулях автоматически становится публичным API корня.
- `jrsonnet-macros` жёстко прописывает пути `jrsonnet_evaluator::function::builtin::{Builtin, StaticBuiltin}`, `jrsonnet_evaluator::typed::__typed_macro_prelude`, `jrsonnet_evaluator::Thunk::memoized`, `jrsonnet_evaluator::in_description_frame`, `jrsonnet_gc::{Trace, Scope, IStr}`.
- В `jrsonnet-gc` перестановки между модулями для внешних крейтов безопасны (все `mod` приватные), значимы только имена в `lib.rs:103-135` и макросы.

---

## 7. Чего в истории нет (явно)

1. Причин, по которым `feature/proper-tco`, `feature/try-boa-gc`, `refactor/preparsed-calls`, `feat/saner-memory-layout` не влиты.
2. Обоснования существования двух GC-бэкендов и выбора marksweep по умолчанию.
3. Описания `BackendOps`/`GENERATIONAL`/`epoch`/`RememberedCell` — ни комментариев, ни текста коммитов; упомянутый в `jrsonnet-gc/src/lib.rs:84` «design write-up» в репозитории отсутствует.
4. Мотивации в сообщениях всех 8 коммитов PR и большинства ключевых коммитов evaluator 2026 года (`1979dbda`, `d5225b82`, `be410fc5`, `3c251da0`, `7bd5bbd0`, `b915f23c`) — у них только subject. Исключения с телом: `cf33b6ed` («Inspired by GHC closures»), `a102a18f` (про im-rc), `faca88a4` (issue 195), `ab6ba993`, `7b8b823d`, `028057c8`, `ab385dd4`.
5. Атрибуции rust-analyzer как источника структуры rowan-парсера/sourcegen.
6. Пошаговой истории разработки `jrsonnet-gc`: крейт появляется целиком в `6d019310`.
7. Содержимого у корневого файла `Trace` (пустой).
