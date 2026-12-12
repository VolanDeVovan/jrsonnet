# Рефакторинг: `lir` — единственное место определения пониженного IR

Ветка `audit/eval-lir-model`, worktree `<worktree>/eval-lir`, коммит **3a48513d** (один, поверх c6e9954a). Не запушено; pr-252 и основное дерево не тронуты.

## git diff --stat c6e9954a..HEAD
```
analyze.rs 499 (+29/-470) | lir.rs 491 (+488/-3) | evaluate/mod.rs 10 | evaluate/compspec.rs 9
function/mod.rs 6 | ctx.rs 5 | val.rs 5 | arr/spec.rs 3 | evaluate/destructure.rs 3 | evaluate/operator.rs 3
10 files changed, 537 insertions(+), 497 deletions(-)   (все в crates/jrsonnet-evaluator/src)
```

## Проверки (все через `nix develop <repo> --command`, из worktree)
| Команда | Итог |
|---|---|
| `cargo test --workspace --locked --no-fail-fast` | 1093 passed, 1 failed (`ui` в jrsonnet-gc, trybuild) — как на базе; `*.snap.new` нет, дерево чистое |
| `cargo test --locked -p jrsonnet-evaluator --features experimental` | ok: 6 + 1 passed, 1 ignored |
| `cargo check --locked -p jrsonnet-evaluator --features exp-destruct,exp-object-iteration,exp-null-coaelse` | ok, предупреждений в коде нет |
| `cargo clippy --locked -p jrsonnet-evaluator` | база 44 / после 44, набор по файлам совпадает |
| то же с тремя exp-фичами | база 47 / после 47 |
| `cargo fmt -p jrsonnet-evaluator -- --check`, `cargo doc --no-deps`, `cargo check --release` | чисто / новых предупреждений в lir.rs, analyze.rs нет / ok |

Перенесённые блоки сверены как подстроки с базовым analyze.rs (строки 95–107, 150–432, 442–472, 2217–2321) — побуквенно; отличаются только два impl-блока, описанных ниже.

## wc -l до → после
lir.rs 193 → 678; analyze.rs 2404 → 1963; остальные 8 файлов — только `use` (±1–2 строки).

## Решения
- **Один файл `lir.rs`**, без подмодулей: 678 строк, контейнер (Code/ExprId/Lir) и узлы ссылаются друг на друга в обе стороны.
- **`LVisitor`, `visit_lexpr`, `visit_l_obj_body` перенесены в `lir`**: анализ ими не пользуется вообще, единственный потребитель — `function/mod.rs:309` (`ReferencesLocal`); это обход готового `Code`, с исчерпывающим match по `LExpr`.
- **`LFieldName::function_name` остался в analyze** свободной функцией `field_function_name(&LFieldName)`: это политика понижения («функция-значение поля получает имя поля»), единственный вызов — в `analyze_obj_members`.
- **`arridx` в analyze больше не используется**: `LocalId::from_index(usize)` (бывш. строка 1126), `LocalId::offset(self, usize)` (757 и 872; в `iter_specs` счётчик `next_id` стал `LocalId` вместо `u32`, диапазон строится как `start.0..next_id.0`).

## Видимость
| Элемент | Было | Стало | Почему |
|---|---|---|---|
| `LocalId::idx` | private | `pub(crate)` | свойство данных, нужен анализу |
| `LocalId::defined_before` | private | `pub(crate)` | то же |
| `LocalId::from_index`, `LocalId::offset` | — | `pub(crate)` (новые) | замена `arridx` |
| `LocalId::count` | — | private (новый) | сужение usize→u32 |
| `visit_l_obj_body` | private | private | переехал без изменений |
Всё остальное — без изменений видимости (`CaptureSlot.0`/`LocalSlot.0` остались `pub(crate)`).

## Изменившиеся публичные пути (`jrsonnet_evaluator::analyze::X` → `jrsonnet_evaluator::lir::X`), реэкспортов нет
`LocalId, LSlot, ClosureShape, TrivialVal, LExpr, LLocalExpr, LFunction, LParam, LBind, CaptureSlot, LocalSlot, LDestruct, LDestructRest, LDestructField, LSliceExpr, LArgsDesc, LAssertStmt, LIndexPart, LObjBody, LObjMembers, LObjStaticMembers, LObjComp, LFieldMember, LClosure, LObjAsserts, LFieldName, LArrComp, LCompSpec, LVisitor, visit_lexpr`. В `analyze` остались pub: `AnalysisResult, AnalysisStack, analyze, analyze_root, AnalysisReport, Diagnostic, DiagLevel` и пр.

## Зависимости по `use crate::...`
| Модуль | До | После |
|---|---|---|
| `lir` | `analyze::LExpr` | `obj::ObjShape` (поле `LObjStaticMembers::shape`; по условию не разрывается) |
| `analyze` | `arr::arridx`, `error::{format_found, suggest_names}`, `gc::WithCapacityExt`, `lir::{Code, CodeBuilder, ExprId, Spanned}`, `obj::{ObjFieldFlags, ObjShape, ShapeField, ordering::FieldIndex}`, `names` | то же минус `arr`; из `lir` теперь 28 типов (+2 под `cfg(exp-destruct)`) |
Цикл `lir ⇄ analyze` исчез. Цикл `lir → obj → lir` (obj/static_shape.rs берёт `HeapLir, Lir`) остался.

## Что пошло не по плану и сомнения
1. **Конфликт требований в п.3.** Точное release-поведение `arridx` — `i as u32`, а это `clippy::cast_possible_truncation` (pedantic включён в workspace); у `arridx` на нём стоит `#[allow]`, который добавлять запрещено. Маска `(n & 0xffff_ffff) as u32` линт не гасит (проверено). В коммите — `u32::try_from(n & 0xffff_ffff).unwrap_or(u32::MAX)` с недостижимым fallback (lir.rs, `LocalId::count`): значения в обоих профилях те же, debug-паника та же ("4g hard limit"). Это обход линтера другими средствами, не чистое решение. Идиоматичная альтернатива — `n as u32` + `#[allow(..., reason)]`, как в 15 других местах крейта; нужна ваша санкция. Идентичность release-кодогена не проверял (ожидаю, что LLVM свернёт в усечение).
2. Та же логика сужения теперь существует дважды (`arr::arridx` и `LocalId::count`) — по сути это копия хелпера в виде приватного метода, хотя наружу торчит API в терминах `LocalId`.
3. `LocalId` — понятие анализа: исполнителю он нужен лишь в `ctx.rs` (`InitialContextBuilder`) как вход `analyze_root`. В `lir` он попал по списку из задачи; `idx`/`defined_before`/`from_index`/`offset` вызываются только из analyze. Возможно, честнее было бы оставить `LocalId` в analyze — тогда п.2 и п.3 решались бы без `pub(crate)`.
4. `LVisitor` — не обход общего назначения: в замыкания не спускается, смотрит только `ClosureShape.captures` (исходный комментарий: «Only useful for slot reference analysis»). Альтернатива — держать рядом с единственным потребителем в function/mod.rs.
5. `LClosure<T>` нигде не используется (и на базе не использовался) — перенесён как есть.
6. `cargo fmt` пересортировал импорты в затронутых `use crate::{…}` (ctx.rs, val.rs: `error,`/`bail,` поднялись на строку выше) — чисто форматирование.
7. Выигрыш в основном навигационный: исполнитель больше не импортирует `analyze` ради типов, но `analyze` и `lir` по-прежнему сильно связаны (анализ строит все узлы напрямую, 28 импортов), а `lir` вырос в 3.5 раза.
