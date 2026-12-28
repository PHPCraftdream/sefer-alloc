// expect: is not preceded
enum Taken {
    Keep,
    Stop,
}

struct Ingress;

impl Ingress {
    fn take(&mut self, mut f: impl FnMut(usize) -> Taken) {
        f(0);
    }
}

struct AllocCore;

impl AllocCore {
    fn take_valid_ingress_resume(&mut self) -> Option<usize> {
        None
    }
    fn sweep_slot_slice(&mut self, slot: usize) -> Option<*mut u8> {
        let _ = slot;
        None
    }
    fn drain_notified_slot(&mut self, i: usize) -> Option<*mut u8> {
        let _ = i;
        None
    }
    fn process_ingress(&mut self, ingress: &mut Ingress) -> Option<*mut u8> {
        let mut hit = None;
        ingress.take(|i| {
            hit = self.drain_notified_slot(i);
            Taken::Stop
        });
        if let Some(slot) = self.take_valid_ingress_resume() {
            self.sweep_slot_slice(slot);
        }
        hit
    }
}
