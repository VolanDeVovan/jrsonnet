pub fn ping(n: u32) -> u32 {
    if n == 0 { return 0; }
    let crate::Holder06 { b } = crate::holder06();
    b.pong(n - 1)
}
