# SCC_ANALYSIS — сильно связные компоненты графов зависимостей

Исходный коммит: `c6e9954a78c1636d55d26939e11eebb3b5d7639c` (ветка `pr-252`).
Источник рёбер: SCIP-индекс `rust-analyzer` (разрешение имён и типов компилятором-фронтендом, конфигурация по умолчанию: цель хоста, default features, бэкенд `marksweep`), обработка — `audit/tools/graph.py`. Тестовый код исключён. Полный перечень рёбер с файлом и строкой каждого места использования — в `DEPENDENCY_GRAPH.json`.

## 1. Определения графов

| граф | вершина | ребро A → B |
|---|---|---|
| `crates` | пакет workspace | зависимость в `Cargo.toml` |
| `modules` | модуль (файл или inline-`mod`) | код, написанный в A, именует элемент, определённый в B |
| `module_siblings` | дочерние модули одного родителя | то же, поднятое до детей общего предка (определение `module-cycle` в deslop-please) |
| `things` | тип вместе со всеми своими `impl`, свободная функция, константа, макрос | любое упоминание (аналог `tangle`) |
| `types_struct` | тип | поле/вариант A имеет тип B (владение данными) |
| `types_full` | тип | определение или любой `impl` A упоминает B |
| `calls` | функция/метод | статически разрешённый вызов или взятие по имени |
| `calls_dyn` | функция/метод | `calls` + от метода трейта ко всем его реализациям в крейте (верхняя оценка динамической диспетчеризации) |
| `subsystems` | подсистема (ручная группировка модулей, см. JSON) | агрегат `modules` |

Графы не смешиваются: `calls` описывает рекурсию исполнения, `modules`/`subsystems` — архитектурную раскладку, `types_struct` — владение.

Ограничения источника (зафиксированная неопределённость):
- код, порождаемый derive- и attribute-макросами (`#[derive(Trace)]`, `#[builtin]`, `Typed`), в индекс не попадает; он ссылается почти исключительно на `jrsonnet_gc`/`jrsonnet_evaluator` из других крейтов и на внутрикрейтовые SCC не влияет, но это не проверено раскрытием каждого макроса;
- вызовы через `fn`-указатели и `dyn`-объекты, чей трейт определён вне крейта, в `calls_dyn` не представлены; они перечислены вручную в ARCHITECTURE_AUDIT.md §3;
- анализируется одна cfg-конфигурация; `backend/mmtk/*` в графы не входит (сборка под `--features mmtk` проверена отдельно, графы для неё не строились).

## 2. Граф crates

Ацикличен (гарантируется Cargo). `jrsonnet-gc-derive ← jrsonnet-gc ← {jrsonnet-ir, jrsonnet-types} ← jrsonnet-evaluator ← jrsonnet-stdlib ← jrsonnet-cli ← cmds`; `jrsonnet-lexer ← {jrsonnet-ir-parser, jrsonnet-rowan-parser}`; `jrsonnet-rowan-parser ← jrsonnet-formatter`. Полный список — `DEPENDENCY_GRAPH.json#/crates`.

## 3. Сводка SCC по крейтам
### jrsonnet-evaluator

| граф | вершин | рёбер | SCC>1 (размеры) |
|---|---:|---:|---|
| modules | 40 | 231 | 29 |
| things | 471 | 1995 | 194, 25, 13, 4, 3, 3, 2, 2 |
| types_struct | 200 | 345 | 13, 3, 2, 2 |
| types_full | 249 | 881 | 66, 23, 10, 4, 3, 2, 2 |
| calls | 830 | 1497 | 29, 14, 3, 2, 2, 2 |
| calls_dyn | 875 | 1638 | 117, 14, 6, 5, 3, 3, 3, 3, 2, 2, 2, 2 |

Соседние модули под `lib` (определение deslop-please): SCC из 16: `analyze`, `arr`, `ctx`, `error`, `evaluate`, `function`, `import`, `integrations`, `lir`, `manifest`, `obj`, `owned`, `stdlib`, `tla`, `typed`, `val`

### jrsonnet-gc

| граф | вершин | рёбер | SCC>1 (размеры) |
|---|---:|---:|---|
| modules | 25 | 119 | 19 |
| things | 175 | 567 | 71, 6, 2, 2 |
| types_struct | 64 | 74 | 7 |
| types_full | 83 | 262 | 35, 4, 2 |
| calls | 472 | 706 | 2 |
| calls_dyn | 486 | 784 | 17, 16, 15, 9, 2 |

Соседние модули под `lib` (определение deslop-please): SCC из 16: `backend`, `barrier`, `buffer`, `build`, `cells`, `gcbox`, `global`, `heap`, `istr`, `member`, `root`, `scope`, `slice`, `slots`, `thread`, `trace`

### jrsonnet-rowan-parser

| граф | вершин | рёбер | SCC>1 (размеры) |
|---|---:|---:|---|
| modules | 12 | 37 | 3 |
| things | 144 | 756 | 54, 29 |
| types_struct | 102 | 137 | — |
| types_full | 107 | 426 | 54, 3 |
| calls | 535 | 643 | 18 |
| calls_dyn | 535 | 718 | 18 |

Соседние модули под `lib` (определение deslop-please): SCC из 3: `ast`, `generated`, `language`

Соседние модули под `lib` (определение deslop-please): SCC из 3: `event`, `marker`, `parser`

### jrsonnet-ir

| граф | вершин | рёбер | SCC>1 (размеры) |
|---|---:|---:|---|
| modules | 6 | 7 | — |
| things | 58 | 137 | 22, 10, 2 |
| types_struct | 40 | 73 | 22 |
| types_full | 45 | 80 | 22 |
| calls | 32 | 39 | 9 |
| calls_dyn | 46 | 53 | 9 |

### jrsonnet-ir-parser

| граф | вершин | рёбер | SCC>1 (размеры) |
|---|---:|---:|---|
| modules | 0 | 0 | — |
| things | 34 | 119 | 17 |
| types_struct | 2 | 1 | — |
| types_full | 3 | 3 | — |
| calls | 46 | 166 | 17 |
| calls_dyn | 46 | 166 | 17 |

Подсистемы (`subsystems`): в evaluator одна SCC из 8 подсистем из 9 (вне её только `gc glue`), в gc — одна SCC из всех 6, в rowan-parser — SCC `{syntax kinds, syntax tree}` (артефакт каталога `generated`, см. §6).

## 4. jrsonnet-evaluator

### 4.1 Что именно рекурсивно

Граф статических вызовов даёт SCC из 29 функций, и она лежит всего в трёх модулях верхнего уровня:

- `evaluate` (25 функций: `evaluate`, `evaluate_apply`, `evaluate_call`, `evaluate_obj_body`, `evaluate_import`, `evaluate_thunk`, `compspec::*`, `operator::evaluate_binary_op`, …),
- `function` (3: `FuncDesc::call`, `LocalFunc::evaluate_prepared`, `PreparedFuncVal::call`),
- корень крейта (1: `State::import_resolved_in`).

Это и есть взаимная рекурсия eval/apply/import, требуемая семантикой языка. Вторая SCC (14 функций) целиком внутри `analyze` — рекурсивный обход AST. С учётом динамической диспетчеризации (`calls_dyn`) компонента вырастает до 117 функций и захватывает `arr::spec`, `obj`, `val`, `manifest`, `stdlib::format`, `typed` — это ленивые thunks, ленивые массивы и поля объектов, вызываемые через `dyn ThunkValue`, `dyn ArrayLike`, `dyn Unbound`, `dyn Builtin`.

Структурный граф типов (`types_struct`) даёт SCC из 13 типов в четырёх модулях: `val::{HeapVal, HeapThunk}`, `obj::{HeapObj, ObjValueInner, ObjHead, HeapCacheValue, HeapOptSupThis}`, `ctx::{HeapContext, ContextInternal, ContextHead, Captures, HeapPackedContextSupThis}`, `function::FuncDesc`. Значение содержит функцию и объект; функция и объект содержат окружение; окружение содержит thunks; thunk содержит значение. Это цикл владения данными, прямое следствие замыканий и ленивости.

Итог: рекурсия исполнения требует цикла `evaluate ↔ function ↔ State`, владение данными — цикла `val ↔ obj ↔ ctx ↔ function`. Остальные 9–10 модулей SCC (`analyze`, `lir`, `error`, `typed`, `manifest`, `stdlib`, `tla`, `owned`, `import`, `integrations`) входят в неё не из-за рекурсии, а через рёбра типов и удобства API.

### 4.2 Минимальное множество обратных рёбер

Точное решение (DP по подмножествам) для 16 модулей верхнего уровня: из 97 рёбер внутри SCC нужно развернуть минимум 27, чтобы получить слоистую структуру.

```
SCC of 16 modules, 97 edges inside; min feedback arc set by 'edges' = 27
layering (low -> high): analyze < lir < error < ctx < arr < function < obj < typed < val < stdlib < evaluate < import < integrations < manifest < owned < tla
  BACK        typed -> val          refs=188 items=22  typed/mod.rs:10  [LocalVal#×114, LocalVal#Arr#×10, LocalVal#Str#×8, impl#[`LocalVal<'s>`]value_type().×7, LocalVal#Num#×7, LocalVal#Obj#×5, impl#[`LocalVal<'s>`]string().×5, impl#[`StrValue<'s>`]into_flat().×4]
  BACK          arr -> val          refs= 81 items=12  arr/mod.rs:10  [LocalVal#×45, impl#[`Thunk<'s>`]evaluated().×10, HeapVal#×9, LocalVal#Num#×4, HeapThunk#×3, ThunkValue#×2, impl#[`LocalVal<'s>`]string().×2, impl#[HeapVal][RootClone]root().×2]
  BACK      analyze -> lir          refs= 67 items=11  analyze.rs:33  [ExprId#×42, Spanned#×7, Code#×4, CodeBuilder#×3, impl#[`Spanned<T>`]new().×3, Spanned#value.×3, impl#[CodeBuilder][Default]default().×1, impl#[CodeBuilder]push().×1]
  BACK          obj -> val          refs= 37 items= 8  obj/mod.rs:25  [LocalVal#×20, HeapThunk#×4, HeapVal#×3, ThunkValue#×2, impl#[HeapThunk]read().×2, impl#[`ThunkRead<'s>`]finish().×2, impl#[`Thunk<'s>`]lazy().×2, LocalVal#Func#×2]
  BACK          arr -> function     refs= 21 items= 8  arr/mod.rs:10  [NativeFn!×5, HeapPreparedFuncVal#×5, impl#[`NativeFn<'s, D>`]prepared().×3, NativeFn#×2, CallLocation#×2, names!×2, impl#[`CallLocation<'static>`]native().×1, impl#[`PreparedFuncVal<'s>`]call().×1]
  BACK          arr -> obj          refs= 20 items=10  arr/spec.rs:10  [LocalObj#×5, HeapObj#×3, impl#[`LocalObj<'s>`]get_or_bail().×2, impl#[`LocalObj<'s>`]get_lazy_or_bail().×2, LocalObjBuilder#×2, impl#[`LocalObjBuilder<'s>`]field().×2, impl#[`LocalObjBuilder<'s>`]with_capacity().×1, impl#[`ObjMemberBuilder<ValueBuilder<'_, 's>>`]value().×1]
  BACK     function -> val          refs= 19 items= 4  function/mod.rs:12  [LocalVal#×15, HeapVal#×2, LocalVal#Func#×1, impl#[`Thunk<'s>`]evaluate().×1]
  BACK      analyze -> obj          refs= 16 items=11  analyze.rs:34  [ObjShape#×3, ObjFieldFlags#×2, FieldIndex#×2, ShapeField#×2, impl#[ObjFieldFlags]new().×1, impl#[FieldIndex]next().×1, ShapeField#name.×1, ShapeField#flags.×1]
  BACK     function -> evaluate     refs= 15 items= 5  function/mod.rs:16  [destruct().×5, ensure_sufficient_stack().×3, evaluate().×3, evaluate_trivial().×2, expr_thunk().×2]
  BACK          ctx -> obj          refs= 11 items= 4  ctx.rs:12  [HeapOptSupThis#×6, impl#[`OptSupThis<'s>`]new().×3, impl#[HeapOptSupThis]is_some().×1, impl#[`OptSupThis<'s>`]get().×1]
  BACK          ctx -> val          refs= 11 items= 4  ctx.rs:12  [HeapThunk#×7, LocalVal#×2, impl#[HeapThunk]read().×1, impl#[`ThunkRead<'s>`]finish().×1]
  BACK     function -> owned        refs=  6 items= 3  function/builtin.rs:7  [Val#×4, impl#[Val]from_val().×1, impl#[Val]to_val().×1]
  BACK          val -> manifest     refs=  6 items= 3  val.rs:22  [ManifestFormat#×3, ToStringFormat#×2, ManifestFormat#manifest().×1]
  BACK        owned -> tla          refs=  5 items= 2  owned.rs:18  [TlaArg#×3, apply_tla_in().×2]
  BACK      analyze -> arr          refs=  4 items= 1  analyze.rs:30  [arridx().×4]
  BACK      analyze -> error        refs=  4 items= 2  analyze.rs:31  [format_found().×2, suggest_names().×2]
  BACK          val -> evaluate     refs=  4 items= 2  val.rs:20  [evaluate_compare_op().×2, evaluate_mod_op().×2]
  BACK          arr -> typed        refs=  3 items= 2  arr/mod.rs:10  [IntoUntyped#×2, IntoUntyped#into_untyped().×1]
  BACK        error -> import       refs=  3 items= 1  error.rs:11  [ResolvePathOwned#×3]
  BACK        error -> obj          refs=  3 items= 2  error.rs:11  [LocalObj#×2, impl#[`LocalObj<'s>`]fields_ex().×1]
  BACK     function -> typed        refs=  3 items= 3  function/native.rs:10  [FromUntyped#×1, IntoUntyped#×1, Typed#×1]
  BACK      analyze -> function     refs=  2 items= 1  analyze.rs:1235  [names!×2]
  BACK          arr -> evaluate     refs=  2 items= 1  arr/spec.rs:13  [evaluate().×2]
  BACK        error -> function     refs=  2 items= 1  error.rs:13  [CallLocation#×2]
  BACK        error -> stdlib       refs=  2 items= 1  error.rs:15  [FormatError#×2]
  BACK        error -> typed        refs=  2 items= 1  error.rs:16  [TypeLocError#×2]
  BACK          obj -> evaluate     refs=  2 items= 1  obj/mod.rs:29  [evaluate_add_op().×2]
```

Чтение таблицы: «BACK a -> b» — ребро, идущее против наилучшего возможного расслоения. Обратных рёбер 28 % — цикл не случаен и не устраняется перестановкой нескольких элементов. При этом рёбра из первоначальной диагностики (`analyze → arr` через `arridx`, `arr → analyze` через `TrivialVal`) — два самых слабых звена (4 и 2 упоминания).

### 4.3 Обязательные к исследованию рёбра

| ребро | место | причина | назначение | класс |
|---|---|---|---|---|
| `analyze → arr` (`arridx`) | `analyze.rs:757, 872, 1126`; опр. `arr/mod.rs:295` | вызов хелпера «usize → u32» | арифметика `LocalId` | случайное распределение ответственности: хелпер «индекс массива» использован для номера локала |
| `arr → analyze` (`TrivialVal`) | `arr/spec.rs:132`; опр. `analyze.rs:151` | `impl ArrayCheap for HeapLir<[TrivialVal]>` | массив констант из LIR | распределение ответственности: тип данных LIR определён в модуле прохода анализа |
| `lir ↔ analyze` | `lir.rs:12, 57` (`Code { exprs: Box<[LExpr]> }`); `analyze.rs:33` | арена хранит узлы; узлы хранят `ExprId` | представление пониженного IR | модель данных разрезана по двум модулям |
| `FuncDesc::call → evaluate` | `function/mod.rs:92` | статический вызов | исполнение тела функции | необходимо при существующей модели исполнения (рекурсивный tree-walking, прямой вызов на горячем пути) |
| `evaluate → function` | `evaluate/mod.rs` (`evaluate_apply`, `evaluate_call`) | статический вызов | применение функции | семантически необходимо (apply) |
| `HeapVal → FuncDesc` | `val.rs:486` `Func(Member<FuncDesc>)` | поле варианта | функция — значение первого класса | семантически необходимо; владение данными |
| `EvaluationStateInternals → FileData → HeapVal` | `lib.rs:210`, `lib.rs:173` (`Option<Global<HeapVal>>`) | поля | кеш вычисленных импортов | семантически необходимо: `import` — выражение с мемоизацией результата по файлу |
| `evaluate_import → with_state → State` | `evaluate/mod.rs:316, 406`; `lib.rs:241` | вызов, thread-local | разрешение и кеширование импорта во время вычисления | необходимо при существующей модели (состояние через thread-local) |
| `val → evaluate` (`evaluate_compare_op`, `evaluate_mod_op`) | `val.rs:754, 757` | `LocalVal::try_cmp`, `try_mod` | удобные методы публичного API | публичный API; перенос операторов в отдельный модуль не меняет число обратных рёбер (см. ALTERNATIVE_DESIGNS E2) |
| `obj → evaluate` (`evaluate_add_op`) | `obj/mod.rs:1219` | свёртка `+:` по цепочке `super` | семантика `field+: value` | семантически необходимо (значение поля зависит от оператора `+`) |
| `arr::spec → evaluate` | `arr/spec.rs:338` | вычисление элемента по `ExprId` | ленивые массивы | необходимо: ленивость + отсутствие лишней аллокации thunk на элемент |
| `error → {obj, function, import, stdlib, typed, analyze}` | `error.rs:11–16, 117` | варианты `ErrorKind` несут доменные данные | единый тип ошибки | публичный API (`Error`/`ErrorKind`) |

## 5. jrsonnet-gc

```
SCC of 16 modules, 75 edges inside; min feedback arc set by 'edges' = 16
layering (low -> high): gcbox < scope < thread < global < trace < backend < barrier < buffer < member < root < slice < cells < build < heap < istr < slots
  BACK       thread -> heap         refs= 56 items=17  thread.rs:8  [HeapInner#×15, HeapError#×14, Config#×7, impl#[HeapInner]destroy().×3, impl#[HeapInner]depth().×3, Stats#×2, impl#[HeapInner]create().×2, impl#[HeapInner]leak().×1]
  BACK      backend -> heap         refs= 48 items=18  backend/mod.rs:6  [HeapInner#×17, Config#min_heap.×5, Config#×4, HeapError#×4, Stats#×4, Config#nursery.×2, Config#growth.×1, Config#poison_freed.×1]
  BACK        scope -> heap         refs= 35 items=17  scope.rs:11  [HeapInner#×8, impl#[HeapInner]roots_len().×3, Heap#×2, Stats#×2, impl#[HeapInner]truncate_roots().×2, impl#[HeapInner]depth().×2, impl#[HeapInner]alloc_raw().×2, impl#[HeapInner]no_gc().×2]
  BACK        scope -> build        refs= 23 items= 4  scope.rs:9  [Builder#×9, Fresh#×6, impl#[`Builder<'w, 's>`]new().×4, impl#[`Fresh<'_, T>`]into_inner().×4]
  BACK        gcbox -> trace        refs= 22 items= 9  gcbox.rs:3  [Trace#×9, DropKind#×3, Visitor#×3, Trace#DROP.×2, Trace#NEEDS_TRACE.×1, DropKind#None#×1, DropKind#Send#×1, Trace#NON_MOVING.×1]
  BACK        scope -> root         refs= 20 items= 5  scope.rs:13  [Rootable#×7, Rootable#Rooted#×7, relifetime().×3, Rootable#visit_locals().×2, Rootable#unroot().×1]
  BACK         heap -> istr         refs= 19 items=11  heap.rs:20  [StrHeader#×6, StrPool#×3, impl#[StrPool]take_allocated().×2, impl#[StrPool]new().×1, impl#[StrPool]orphan_all().×1, impl#[StrPool]intern().×1, impl#[StrPool]alloc_loose().×1, impl#[StrPool]promote().×1]
  BACK        scope -> trace        refs= 11 items= 1  scope.rs:15  [Trace#×11]
  BACK        scope -> slots        refs=  9 items= 4  scope.rs:14  [InlineSlots#×6, impl#[`InlineSlots<H, T>`]VTABLE.×1, impl#[`InlineSlots<H, T>`]box_layout().×1, impl#[`InlineSlots<H, T>`]init().×1]
  BACK        trace -> member       refs=  9 items= 4  trace.rs:18  [Member#×4, OptMember#×3, impl#[`Member<T>`]slot().×1, impl#[`OptMember<T>`]slot().×1]
  BACK      backend -> barrier      refs=  6 items= 2  backend/mod.rs:4  [RememberedCell#×5, impl#[RememberedCell]trace().×1]
  BACK        trace -> root         refs=  4 items= 2  trace.rs:354  [Rootable#×2, RootClone#×2]
  BACK       buffer -> heap         refs=  3 items= 2  buffer.rs:61  [impl#[HeapInner]alloc_buffer().×2, impl#[HeapInner]free_buffer().×1]
  BACK       global -> heap         refs=  3 items= 1  global.rs:92  [impl#[HeapInner]globals().×3]
  BACK        scope -> member       refs=  3 items= 2  scope.rs:12  [Member#×2, impl#[`Member<T>`]raw().×1]
  BACK      barrier -> heap         refs=  1 items= 1  barrier.rs:66  [impl#[HeapInner]remember().×1]
```

- Статический граф вызовов почти ацикличен (одна SCC из двух функций в `istr`). Циклы в gc — это не рекурсия исполнения, а взаимное знание типов.
- `types_struct`: SCC из 7 типов — `gcbox::{RawGc, Header, VTable, TraceFn, DropFn, SizeFn}` и `trace::Visitor`. Заголовок объекта хранит vtable с функцией трассировки, функция трассировки принимает `Visitor`, `Visitor` копит `RawGc`. Это неустранимая рекурсия представления точного трассирующего GC.
- `calls_dyn`: SCC по 15–17 функций — рекурсивные реализации `Trace::trace`, `RootClone::root`, `RootClone::copy_unrooted` для контейнеров (`Vec<T>`, `Option<T>`, `GcCell<T>`…), т.е. структурная рекурсия по типам.
- Модульная SCC из 16: минимум 16 обратных рёбер из 75 (21 %). Крупнейшие: `thread → heap`, `backend → heap`, `scope → heap`, `gcbox → trace`.

| ребро | место | причина | класс |
|---|---|---|---|
| `backend → barrier` (`RememberedCell`) | `backend/mod.rs:4, 38`; `backend/marksweep.rs:65, 104`; опр. `barrier.rs:12` | тип параметра `BackendOps::remember` и элемента remembered set | распределение ответственности (тип контракта бэкенда лежит у клиента) |
| `barrier → backend` (`GENERATIONAL`, `epoch`) | `barrier.rs:32–33, 45–49` | барьер записи спрашивает у бэкенда, нужен ли он, и текущую эпоху | требование GC: поколенческий сборщик ⇒ барьер записи знает бэкенд |
| `heap ↔ backend` | `heap.rs:197` (`backend: UnsafeCell<Backend>`), `heap.rs:505, 519`; `backend/marksweep.rs:206–222, 619–623` | куча владеет бэкендом и передаёт себя в `collect`; бэкенд читает корни, pending, globals, эпоху строк | требование GC: сборщик обязан видеть корни мутатора; для mmtk — upcall из рабочих потоков (`backend/mmtk/scanning.rs`) |
| `scope ↔ heap` | `scope.rs:241` (`HeapInner::{push_root, alloc_raw, post_alloc}`); `heap.rs:221` (`Heap::scope`) | rooting и аллокация; публичный вход `Heap::scope` | требование GC + публичный API |
| `thread ↔ heap` | `thread.rs:8`; `heap.rs:209, 240` | «одна куча на поток» через TLS; `Heap`-хэндл регистрируется в потоке | модель исполнения + публичный API |
| `trace → member`, `member → scope` | `trace.rs:18, 30` (`Visitor::visit(&Member<T>)`); `member.rs:42` | публичный API трассировки; `Member::get(&Scope)` | публичный API / rooting |
| `gcbox ↔ trace` | `gcbox.rs:3, 100`; `trace.rs:17, 24` | vtable строится из `T: Trace`; `Visitor` копит `RawGc` | требование GC (рекурсия представления) |
| `heap → istr`, `istr → heap` | `heap.rs:20, 455–495`; `istr.rs` (`HeapInner::intern/promote/lookup`) | пул строк живёт в куче и подметается в эпоху сборки | требование GC + раскладка (`StrPool` и `IStr` в одном файле) |
| `global ↔ heap/scope`, `buffer ↔ heap`, `thread ↔ scope` | `global.rs:92, 103, 121`; `buffer.rs:60–61` | постоянные корни и буферы аллоцируются в куче текущего потока | требование GC |

## 6. jrsonnet-rowan-parser

```
SCC of 3 modules, 5 edges inside; min feedback arc set by 'edges' = 2
layering (low -> high): language < ast < generated
  BACK     language -> generated    refs=  7 items= 3  language.rs:3  [SyntaxKind#×5, impl#[SyntaxKind]from_raw().×1, impl#[SyntaxKind]into_raw().×1]
  BACK          ast -> generated    refs=  5 items= 1  ast.rs:3  [SyntaxKind#×5]

SCC of 3 modules, 5 edges inside; min feedback arc set by 'edges' = 2
layering (low -> high): event < marker < parser
  BACK       marker -> parser       refs= 45 items=15  marker.rs:8  [Parser#×12, SyntaxError#×7, Parser#events.×7, ExpectedSyntax#×3, Parser#entered.×2, impl#[Parser]clear_outdated_hints().×2, SyntaxError#Custom#×2, SyntaxError#Custom#error.×2]
  BACK        event -> parser       refs= 15 items= 7  event.rs:9  [LocatedSyntaxError#×4, Parse#×3, SyntaxError#×2, LocatedSyntaxError#error.×2, LocatedSyntaxError#range.×2, Parse#green_node.×1, Parse#errors.×1]
```

- SCC `{ast, generated, language}` существует только после схлопывания каталога `generated/` в одну вершину. На уровне файлов граф ацикличен: `generated::syntax_kinds ← language ← ast ← generated::nodes` (в графе `modules` этой SCC нет; единственная файловая SCC — `event, marker, parser`).
- SCC `{event, marker, parser}`: `parser → event` (`Event`), `event → parser` (`Parse`, `SyntaxError`, `LocatedSyntaxError` — `event.rs:9, 31, 70, 140`), `parser ↔ marker` (`Parser::start → Marker`, `Marker::complete(&mut Parser)` с прямым доступом к `p.events`, `p.entered` — `marker.rs:63–77, 117–122`), `marker → event`. Плюс `Parser::parse → expr` (`parser.rs:104`): состояние парсера знает грамматику.
- Граф вызовов: SCC из 18 грамматических функций — рекурсивный спуск, необходим по построению.
- `things`: SCC 54 — сгенерированные типизированные узлы AST (рекурсивная грамматика); SCC 29 — `Parser`, `Marker`, `CompletedMarker` и грамматические функции.

| ребро | класс |
|---|---|
| `ast → generated` (`SyntaxKind`), `language → generated` | артефакт агрегации по каталогу; файловые зависимости однонаправленные |
| `generated → ast` (`AstNode`, `AstToken`, `AstChildren`, `support::*`), `generated → language` | необходимое направление: сгенерированные узлы реализуют трейты |
| `event → parser` (`Parse`, `SyntaxError`, `LocatedSyntaxError`) | распределение ответственности: результат `Sink` и модель ошибок определены в файле парсера |
| `parser ↔ marker` | необходимая взаимная связь одной абстракции (маркер — ручка в журнал событий парсера), разнесённая по двум файлам ценой pub-полей |
| `parser → grammar-функции` (`Parser::parse → expr`) | распределение ответственности |

## 7. jrsonnet-ir, jrsonnet-ir-parser (для полноты диагностики `tangle`)

- `jrsonnet_ir::expr`: `types_struct` SCC из 22 типов — рекурсивный AST (`Expr` ↔ `ArgsDesc` ↔ `ObjBody` …). Семантически необходимо: грамматика языка рекурсивна.
- `jrsonnet_ir_parser`: SCC из 17 функций — рекурсивный спуск. Необходимо по построению.
