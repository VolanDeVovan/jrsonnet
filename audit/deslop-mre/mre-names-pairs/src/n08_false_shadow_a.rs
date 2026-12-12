pub struct Local;
impl Local { pub fn step(&self) -> u32 { 0 } }
pub fn ping(n: u32) -> u32 {
    let x = Local;
    { let x = crate::mk08(); drop(x); }
    x.step() + n
}
