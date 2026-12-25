export interface Order {
  id: string;
  ownerId: string;
  totalCents: number;
}

export interface OrderStore {
  findById(id: string): Order | undefined;
  deleteById(id: string): boolean;
  listByOwner(ownerId: string): Order[];
}

export function deleteOrder(store: OrderStore, orderId: string, callerId: string): boolean {
  const order = store.findById(orderId);
  if (!order || order.ownerId !== callerId) {
    throw new Error("Forbidden");
  }
  return store.deleteById(orderId);
}

export function listOrders(store: OrderStore, callerId: string): Order[] {
  return store.listByOwner(callerId);
}
